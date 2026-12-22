"""Scoped business corrections. Only 'apply' writes. No network or model SDK."""

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import unicodedata
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def canonical(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(data):
    return hashlib.sha256(canonical(data).encode("utf-8")).hexdigest()


def label(value, limit=80):
    require(isinstance(value, str), "字段值须为字符串，未知事实请省略")
    value = unicodedata.normalize("NFKC", value).strip()
    require(
        0 < len(value) <= limit and value.isprintable(),
        f"请使用 1–{limit} 个可打印字符",
    )
    return value


def fields(obj, required, optional=()):
    require(isinstance(obj, dict), "需要 JSON 对象")
    missing, extra = (
        set(required) - obj.keys(),
        obj.keys() - set(required) - set(optional),
    )
    require(not missing, f"缺字段 {sorted(missing)}")
    require(not extra, f"未知字段 {sorted(extra)}")


def unique(pairs):
    result = {}
    for key, val in pairs:
        key = label(key)
        require(key not in result, f"重复字段 {key}")
        result[key] = val
    return result


def facts(data, empty=False):
    require(isinstance(data, dict) and (empty or data), "条件不能为空")
    require(len(data) <= 32, "单条最多 32 个字段")
    return unique((k, label(v, 160)) for k, v in data.items())


def normalize(p):
    common = ["project", "decision"]
    change = ["when", "result", "why", "example"]
    retire = "retire" in p if isinstance(p, dict) else False
    fields(
        p,
        common + (["retire", "why"] if retire else change),
        ["revise"] if retire else ["replace", "guards", "revise", "source", "tags"],
    )
    out = {k: label(p[k]) for k in common}
    out["why"] = label(p["why"], 500)
    key = "retire" if retire else "replace"
    ids = p.get(key, [])
    require(isinstance(ids, list) and (not retire or ids), "请列明要停用或替换的规则 ID")
    out[key] = sorted({label(i) for i in ids})
    edits = p.get("revise", {})
    require(isinstance(edits, dict), "revise 应为案例 ID 到新期望的映射")
    out["revise"] = {label(k): None if v is None else label(v, 160) for k, v in edits.items()}
    if retire:
        return out
    if "source" in p:
        out["source"] = label(p["source"], 200)
    if "tags" in p:
        require(isinstance(p["tags"], list) and len(p["tags"]) <= 20, "tags 应为最多 20 项的数组")
        out["tags"] = sorted({label(t, 48) for t in p["tags"]})
    out.update(when=facts(p["when"]), result=label(p["result"], 160))
    guards = p.get("guards", [])
    require(isinstance(guards, list) and len(guards) <= 20, "guards 应为不超过 20 条的列表")
    out["guards"] = []
    for i, sample in enumerate([p["example"], *guards]):
        fields(sample, ["text", "facts"] + (["expected"] if i else []))
        row = {
            "text": label(sample["text"], 500),
            "facts": facts(sample["facts"], True),
        }
        if i:
            exp = sample["expected"]
            row["expected"] = None if exp is None else label(exp, 160)
            out["guards"].append(row)
        else:
            require(out["when"].items() <= row["facts"].items(), "正例事实没有覆盖全部条件")
            out["example"] = row
    return out


def compatible(a, b):
    """Two conjunctions can both hold unless a shared field explicitly differs."""
    return all(a[k] == b[k] for k in a.keys() & b.keys())


def select(rules, observed):
    hits, waiting = [], []
    for rid, rule in rules.items():
        when = rule["when"]
        if not compatible(when, observed):
            continue
        missing = sorted(when.keys() - observed.keys())
        if missing:
            waiting.append({"id": rid, "missing": missing})
        else:
            hits.append({"id": rid, **rule})
    values = {item["result"] for item in hits}
    require(len(values) < 2, "存在相互矛盾的命中，请检查历史")
    return {
        "status": "hit" if hits else "need_evidence" if waiting else "no_match",
        "result": next(iter(values), None),
        "hits": hits,
        "waiting": waiting,
    }


def replay(rules, cases):
    changes = []
    for cid, case in cases.items():
        actual = select(rules, case["facts"])["result"]
        if actual != case["expected"]:
            changes.append({"case": cid, **case, "actual": actual})
    return {
        "total": len(cases),
        "passed": len(cases) - len(changes),
        "changes": changes,
    }


def evolve(rules, cases, p, rid):
    rules, cases = dict(rules), dict(cases)
    for old in p.get("retire", p.get("replace", [])):
        require(old in rules, f"找不到有效规则 {old}")
        del rules[old]
    for cid, value in p["revise"].items():
        require(cid in cases, f"找不到案例 {cid}")
        cases[cid] = {**cases[cid], "expected": value}
    if "when" in p:
        rules[rid] = {k: p[k] for k in ("when", "result", "why")}
        cases[rid + ".0"] = {**p["example"], "expected": p["result"]}
        for i, row in enumerate(p["guards"], 1):
            cases[f"{rid}.{i}"] = row
    return rules, cases


def review(history, rules, cases, p):
    """A preview binds the exact proposal to this scope's event history."""
    token = digest(["v1", history, p])
    rid = ("E" if "retire" in p else "R") + token[:10]
    report = {"id": rid, "proposal": p, "status": "blocked"}
    after, after_cases = evolve(rules, cases, p, rid)
    if "when" in p:
        others = {k: v for k, v in after.items() if k != rid}
        duplicates = [
            k for k, v in others.items() if v["when"] == p["when"] and v["result"] == p["result"]
        ]
        if duplicates:
            return {**report, "status": "duplicate", "existing": duplicates}
        overlaps = {k: v for k, v in others.items() if compatible(v["when"], p["when"])}
        conflicts = {k: v for k, v in overlaps.items() if v["result"] != p["result"]}
        if conflicts:
            return {**report, "conflicts": conflicts}
        report["same_result_overlap"] = list(overlaps)
    impact = replay(after, cases)
    report["impact"] = impact
    needed = {item["case"]: item["actual"] for item in impact["changes"]}
    report["checks"] = replay(after, after_cases)
    if needed != p["revise"]:
        report["required_revision"] = needed
    elif report["checks"]["changes"]:
        report["error"] = "新增案例与变更后的规则不一致"
    else:
        report.update(status="ready", token=token)
    return report


def database():
    home = os.getenv("BUSINESS_MEMORY_HOME")
    return (Path(home) if home else Path.home() / ".business-memory") / "rules.sqlite3"


@contextmanager
def connection(path, write=False):
    if not write and not path.exists():
        yield None
        return
    if write:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(
        str(path) if write else path.resolve().as_uri() + "?mode=ro",
        timeout=5,
        uri=not write,
    )
    try:
        with db:
            if write:
                db.execute("BEGIN IMMEDIATE")
                db.execute("""CREATE TABLE IF NOT EXISTS events (
                    project TEXT NOT NULL, decision TEXT NOT NULL, id TEXT PRIMARY KEY,
                    created TEXT NOT NULL, payload TEXT NOT NULL)""")
            elif not db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'"
            ).fetchone():
                yield None
                return
            yield db
    finally:
        db.close()


def state(db, project, decision):
    history, rules, cases = [], {}, {}
    if db is not None:
        rows = db.execute(
            """SELECT id,created,payload FROM events
                            WHERE project=? AND decision=? ORDER BY rowid""",
            (project, decision),
        )
        for rid, created, body in rows:
            p = json.loads(body)
            rules, cases = evolve(rules, cases, p, rid)
            history.append({"id": rid, "created": created, "proposal": p})
    return history, rules, cases


def change(path, data, token=None):
    p = normalize(data)
    with connection(path, token is not None) as db:
        scope = p["project"], p["decision"]
        report = review(*state(db, *scope), p)
        if token is None:
            return report
        require(report.get("token") == token, "提案、历史或检查结果已变化，请重新预览并确认")
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        db.execute(
            "INSERT INTO events VALUES (?,?,?,?,?)",
            (*scope, report["id"], now, canonical(p)),
        )
        history, rules, cases = state(db, *scope)
        check = replay(rules, cases)
        require(
            history[-1]["proposal"] == p and not check["changes"],
            "回读校验失败，已回滚",
        )
        return {
            "status": "applied",
            "id": report["id"],
            "project": scope[0],
            "decision": scope[1],
            "active": len(rules),
            "replay": check,
        }


def query(path, mode, project, decision=None, observed=None):
    project = label(project)
    with connection(path) as db:
        if mode == "catalog" and decision is None:
            names = (
                []
                if db is None
                else [
                    r[0]
                    for r in db.execute(
                        "SELECT DISTINCT decision FROM events WHERE project=? ORDER BY decision",
                        (project,),
                    )
                ]
            )
            return {"project": project, "decisions": names}
        decision = label(decision)
        history, rules, cases = state(db, project, decision)
        if mode == "recall":
            result = select(rules, facts(observed, True))
        elif mode == "replay":
            result = replay(rules, cases)
        elif mode == "history":
            result = {"events": history, "active": list(rules)}
        elif mode == "catalog":
            result = {"rules": rules, "case_count": len(cases)}
        else:
            raise ValueError("未知操作")
        return {"project": project, "decision": decision, **result}


def demo():
    """Exercise the real persistence path without opening the user's database."""
    from tempfile import TemporaryDirectory

    with TemporaryDirectory(prefix="business-memory-") as tmp:
        path = Path(tmp) / "rules.sqlite3"
        scope = {"project": "示例饮品", "decision": "评论分流"}
        original = {"现象": "挂壁", "意图": "询问冲调", "明确投诉": "无"}
        proposal = {
            **scope,
            "when": original,
            "result": "使用咨询",
            "why": "只询问冲调方法，不能凭挂壁判定差评",
            "example": {"text": "杯壁上有粉，怎么搅拌比较好？", "facts": original},
            "guards": [
                {
                    "text": "杯壁粘粉，体验很差，要求退货。",
                    "facts": {"现象": "挂壁", "明确投诉": "有"},
                    "expected": None,
                }
            ],
        }

        def recall(obs, project=scope["project"]):
            return query(path, "recall", project, scope["decision"], obs)

        print("Business Memory   /   隔离演示 · 使用虚构数据")
        print("01   纠错前    杯壁上有粉，怎么搅拌比较好？ →", recall(original)["status"])
        plan = change(path, proposal)
        print("02   用户纠错  只问冲调方法，不能凭挂壁判差评。")
        saved = change(path, proposal, plan["token"])
        print("     模拟确认  已保存", saved["id"], "及一正一反两个案例")
        print(
            "03   换种说法  粉总黏在杯子上，有什么冲泡技巧？ →",
            recall(original)["result"],
        )
        print(
            "     缺少证据  只有“挂壁”两个字 → 还需核实",
            "、".join(recall({"现象": "挂壁"})["waiting"][0]["missing"]),
        )
        print(
            "     明确投诉  杯壁粘粉，体验很差，要求退货 →",
            recall({"现象": "挂壁", "明确投诉": "有"})["status"],
        )
        print("     换个项目  同样的描述 →", recall(original, "其他饮品")["status"])
        broad = {
            **scope,
            "when": {"现象": "挂壁"},
            "result": "差评",
            "why": "假设的新要求",
            "example": {"text": "挂壁，差评", "facts": {"现象": "挂壁"}},
        }
        blocked = change(path, broad)
        print("04   尝试改成“挂壁一律判差评” → 冲突，未写入", list(blocked["conflicts"]))
        impact = change(path, {**broad, "replace": [saved["id"]]})
        print("     即使指定替换，仍需复核这些改判")
        for item in impact["impact"]["changes"]:
            print(
                "     ·",
                item["text"],
                item["expected"] or "无命中",
                "→",
                item["actual"],
            )
        audit = query(path, "replay", **scope)
        print(f"05   原规则回放 {audit['passed']}/{audit['total']} 通过，临时库随即清除。")
        print("演示预置了模型提取的事实。no_match 表示没有适用规则，需另行判断。")


def read_proposal(filename):
    if filename == "-":
        raw = sys.stdin.buffer.read().decode("utf-8-sig")
    else:
        raw = Path(filename).read_text(encoding="utf-8-sig")
    return json.loads(raw, object_pairs_hook=unique)


def main():
    parser = argparse.ArgumentParser(description="Business Memory | 本地业务纠错记忆")
    sub = parser.add_subparsers(required=True, dest="mode")
    sub.add_parser("demo", help="隔离演示，不读取个人库")
    for mode in ("preview", "apply"):
        cmd = sub.add_parser(mode)
        cmd.add_argument("--file", default="-", help="提案 JSON，默认从标准输入读取")
        if mode == "apply":
            cmd.add_argument("--token", required=True, help="确认预览后使用它的 token")
    for mode in ("catalog", "history", "recall", "replay"):
        cmd = sub.add_parser(mode)
        cmd.add_argument("--project", required=True)
        cmd.add_argument("--decision", required=mode != "catalog")
        if mode == "recall":
            cmd.add_argument("--fact", action="append", default=[], help="字段=值，可重复")
    args = parser.parse_args()
    if args.mode == "demo":
        demo()
        return 0
    if args.mode in ("preview", "apply"):
        result = change(database(), read_proposal(args.file), getattr(args, "token", None))
    else:
        pairs = []
        for fact in getattr(args, "fact", []):
            key, sep, val = fact.partition("=")
            require(sep, "事实格式应为 字段=值")
            pairs.append((key, val))
        result = query(database(), args.mode, args.project, args.decision, unique(pairs))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 2 if result.get("status") == "blocked" or result.get("changes") else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(main())
    except (ValueError, OSError, sqlite3.Error) as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
        sys.exit(1)
