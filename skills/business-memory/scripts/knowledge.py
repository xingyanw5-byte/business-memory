"""Personal notebook and searchable view of Business Memory's executable rules."""

import argparse
import json
import os
import re
import sqlite3
import sys
from collections import Counter
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import memory as bm  # noqa: E402

KINDS = ("用户画像", "工作偏好", "业务知识", "纠错经验", "工作流程", "时效规则")
require = bm.require


def today():
    return date.today().isoformat()


def day(s):
    require(isinstance(s, str) and date.fromisoformat(s).isoformat() == s, "日期应为 YYYY-MM-DD")
    return s


def prepare(raw):
    if isinstance(raw, dict) and "retire" in raw:
        bm.fields(raw, ["retire", "reason"])
        return {"retire": bm.label(raw["retire"]), "reason": bm.label(raw["reason"], 300)}
    bm.fields(
        raw, ["project", "kind", "title", "body", "source"], ["tags", "start", "until", "replace"]
    )
    p = {
        k: bm.label(raw[k], limit)
        for k, limit in {
            "project": 80,
            "kind": 10,
            "title": 90,
            "body": 1200,
            "source": 200,
        }.items()
    }
    require(p["kind"] in KINDS, "未知类别")
    tags = raw.get("tags", [])
    require(isinstance(tags, list) and len(tags) <= 20, "tags 应为最多 20 项的数组")
    p["tags"] = sorted({bm.label(t, 48) for t in tags})
    for k in ("start", "until"):
        if k in raw:
            p[k] = day(raw[k])
    if "start" in p and "until" in p:
        require(p["start"] <= p["until"], "截止时间早于开始时间")
    if "replace" in raw:
        p["replace"] = bm.label(raw["replace"])
    return p


def exists(db, table):
    return (
        db is not None
        and db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone()
    )


def notes(db):
    log = []
    if exists(db, "notes"):
        for nid, stamp, body in db.execute("SELECT id,stamp,payload FROM notes ORDER BY rowid"):
            log.append({"id": nid, "created": stamp, **json.loads(body)})
    return log


def current(log, asof):
    end = {x.get("replace", x.get("retire")): x["id"] for x in log}
    for row in log:
        if "retire" in row:
            continue
        successor = end.get(row["id"])
        status = (
            "已停用"
            if successor
            else "未生效"
            if row.get("start", "") > asof
            else "已过期"
            if row.get("until", "9999-12-31") < asof
            else "生效中"
        )
        yield {**row, "status": status, "successor": successor}


def plan(log, p):
    active = {r["id"]: r for r in current(log, today()) if not r["successor"]}
    old = p.get("replace", p.get("retire"))
    previous = active.get(old)
    if old:
        require(previous is not None, "找不到该知识或已被更新")
    scope = previous["project"] if old else p["project"]
    if "retire" not in p:
        require(scope == p["project"], "请勿跨项目替换")
        if old:
            require(
                p.get("start", "") <= today() <= p.get("until", "9999-12-31"),
                "替换立即生效，请到生效日再替换",
            )
        for row in active.values():
            if row["project"] != scope:
                continue
            if all(
                row.get(k) == p.get(k)
                for k in ("kind", "title", "body", "source", "tags", "start", "until")
            ):
                return {"status": "duplicate", "existing": row["id"]}
            if row["id"] != old and row["title"].casefold() == p["title"].casefold():
                return {
                    "status": "blocked",
                    "existing": row,
                    "reason": "同项目已有此标题，请核对后指定 replace",
                }
    token = bm.digest(["kb-v1", today(), log, p])
    return {
        "status": "ready",
        "id": "K" + token[:12],
        "proposal": p,
        "previous": previous,
        "token": token,
    }


def save(path, raw, token=None):
    p = prepare(raw)
    with bm.connection(path, token is not None) as db:
        view = plan(notes(db), p)
        if token is None:
            return view
        require(token == view.get("token"), "提案或库已变化，请重新预览")
        db.execute(
            "CREATE TABLE IF NOT EXISTS notes (id TEXT PRIMARY KEY, stamp TEXT NOT NULL, payload TEXT NOT NULL)"
        )
        db.execute(
            "INSERT INTO notes VALUES (?,?,?)",
            (view["id"], datetime.now(timezone.utc).isoformat(), bm.canonical(p)),
        )
        require(notes(db)[-1]["id"] == view["id"], "未能回读")
        return {"status": "applied", "id": view["id"]}


def scopes(db):
    return (
        []
        if db is None
        else db.execute(
            "SELECT DISTINCT project,decision FROM events ORDER BY project,decision"
        ).fetchall()
    )


def items(db, asof=None, project=None):
    records = [
        r
        for r in current(notes(db), asof or today())
        if not r["successor"] and (not project or project == r["project"])
    ]
    for proj, decision in scopes(db):
        if project and project != proj:
            continue
        history, rules, _ = bm.state(db, proj, decision)
        for event in history:
            rid = event["id"]
            if rid not in rules:
                continue
            r = rules[rid]
            conditions = " 且 ".join(f"{k}={v}" for k, v in r["when"].items())
            records.append(
                {
                    "project": proj,
                    "title": decision,
                    "id": rid,
                    "kind": "纠错经验",
                    "tags": sorted(set(r["when"]) | set(event["proposal"].get("tags", []))),
                    "body": f"{conditions} → {r['result']}。{r['why']}",
                    "source": event["proposal"].get("source", "已保存规则"),
                    "created": event["created"],
                    "status": "生效中",
                    "when": r["when"],
                    "result": r["result"],
                }
            )
    counts = (
        dict(db.execute("SELECT ref,COUNT(*) FROM feedback GROUP BY ref"))
        if exists(db, "feedback")
        else {}
    )
    return [{**r, "reports": counts.get(r["id"], 0)} for r in records]


def report(path, rid, event):
    event = bm.label(event)
    with bm.connection(path, True) as db:
        require(
            any(r["id"] == rid and r["status"] == "生效中" for r in items(db)),
            "只能反馈已生效条目",
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS feedback(ref TEXT,event TEXT,stamp TEXT,PRIMARY KEY(ref,event))"
        )
        cur = db.execute(
            "INSERT OR IGNORE INTO feedback VALUES (?,?,?)",
            (rid, bm.digest(event), datetime.now(timezone.utc).isoformat()),
        )
        return {
            "id": rid,
            "added": cur.rowcount == 1,
            "reports": db.execute("SELECT COUNT(*) FROM feedback WHERE ref=?", (rid,)).fetchone()[
                0
            ],
        }


def terms(text):
    out = set()
    for word in re.findall(r"[a-z0-9]+|[一-鿿]+", text.casefold()):
        if word.isascii() or len(word) <= 2:
            out.add(word)
        else:
            out.update(word[i : i + 2] for i in range(len(word) - 1))
    return out


def rank(row, q):
    if not q:
        return 1
    tokens = terms(q)
    score = 12 if any(q.casefold() == tag.casefold() for tag in row["tags"]) else 0
    for field, weight in [
        (row["title"], 6),
        (" ".join(row["tags"]), 4),
        (row["body"], 2),
        (row["project"], 1),
    ]:
        score += weight * (len(terms(field) & tokens) + 3 * int(q.casefold() in field.casefold()))
    return score


def find(path, q="", project=None, kind=None, limit=8, include_inactive=False):
    require(1 <= limit <= 200, "limit 范围为 1 至 200")
    with bm.connection(path) as db:
        rows = items(db, project=bm.label(project) if project is not None else None)
    matches = [
        (rank(r, q), r)
        for r in rows
        if (include_inactive or r["status"] == "生效中") and (not kind or kind == r["kind"])
    ]
    ordered = sorted(
        (x for x in matches if x[0]), key=lambda x: (-x[0], x[1]["title"], x[1]["id"])
    )
    return {"total": len(ordered), "matches": [r for _, r in ordered[:limit]]}


def timeline(path, rid):
    with bm.connection(path) as db:
        log = notes(db)
        chain = {rid}
        for row in reversed(log):
            if row["id"] in chain:
                chain.add(row.get("replace", row.get("retire", rid)))
        for row in log:
            if row.get("replace", row.get("retire")) in chain:
                chain.add(row["id"])
        rows = [r for r in log if r["id"] in chain]
        require(rows, "未找到知识版本，R 编号请用 memory.py history")
        return rows


def audit(path):
    with bm.connection(path) as db:
        rows = items(db)
        archived = sum(1 for r in current(notes(db), today()) if r["successor"])
        checks = []
        for proj, decision in scopes(db):
            history, rules, cases = bm.state(db, proj, decision)
            archived += sum("when" in e["proposal"] and e["id"] not in rules for e in history)
            checks.append({"project": proj, "decision": decision, **bm.replay(rules, cases)})
        ok = db is None or db.execute("PRAGMA quick_check").fetchone() == ("ok",)
    active = [r for r in rows if r["status"] == "生效中"]
    return {
        "ok": ok and all(not c["changes"] for c in checks),
        "active": len(active),
        "inactive": len(rows) - len(active),
        "archived_versions": archived,
        "rules": sum("when" in r for r in active),
        "projects": dict(Counter(r["project"] for r in active)),
        "categories": dict(Counter(r["kind"] for r in active)),
        "cases": sum(c["total"] for c in checks),
        "passed": sum(c["passed"] for c in checks),
        "failures": [c for c in checks if c["changes"]],
    }


def backup(path):
    require(path.is_file(), "尚无个人库")
    out = path.parent / "backups" / datetime.now().strftime("memory-%Y%m%d-%H%M%S-%f.sqlite3")
    out.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with bm.connection(path) as db:
        require(db is not None, "尚无个人库")
        dest = sqlite3.connect(out)
        try:
            db.backup(dest)
        finally:
            dest.close()
    require(audit(out)["ok"], "备份未通过回放")
    return {"backup": str(out)}


def main():
    parser = argparse.ArgumentParser(description="个人业务知识库")
    sub = parser.add_subparsers(dest="mode", required=True)
    for op in ("overview", "backup", "export"):
        sub.add_parser(op)
    for op in ("preview", "apply"):
        cmd = sub.add_parser(op)
        cmd.add_argument("--file", default="-")
        if op == "apply":
            cmd.add_argument("--token", required=True)
    cmd = sub.add_parser("find")
    group = cmd.add_mutually_exclusive_group(required=True)
    group.add_argument("--project")
    group.add_argument("--all", action="store_true")
    cmd.add_argument("--query", default="")
    cmd.add_argument("--kind", choices=KINDS)
    cmd.add_argument("--limit", type=int, default=8)
    cmd.add_argument("--include-inactive", action="store_true")
    cmd = sub.add_parser("timeline")
    cmd.add_argument("id")
    cmd = sub.add_parser("report")
    cmd.add_argument("id")
    cmd.add_argument("--event", required=True)
    args = parser.parse_args()
    path = bm.database()
    if args.mode == "find":
        return find(path, args.query, args.project, args.kind, args.limit, args.include_inactive)
    if args.mode == "timeline":
        return timeline(path, args.id)
    if args.mode == "overview":
        return audit(path)
    if args.mode == "report":
        return report(path, args.id, args.event)
    if args.mode == "backup":
        return backup(path)
    if args.mode == "export":
        return export(path)
    return save(path, bm.read_proposal(args.file), getattr(args, "token", None))


def export(path):
    from html import escape

    require(path.exists(), "尚无个人库")
    with bm.connection(path) as db:
        rows = items(db)
    active = [r for r in rows if r["status"] == "生效中"]
    cards = []
    e = escape
    for row in sorted(active, key=lambda r: (KINDS.index(r["kind"]), r["project"], r["title"])):
        proj = e(row["project"])
        kind = e(row["kind"])
        badge = "条件规则" if "when" in row else "知识"
        until = " · 截至 " + row["until"] if "until" in row else ""
        tags = " ".join("#" + e(t) for t in row["tags"])
        cards.append(f"""<article data-project="{proj}" data-kind="{kind}">
        <div class="meta">{kind} · {proj}<span>{badge}</span></div>
        <h2>{e(row["title"])}</h2><p>{e(row["body"])}</p><small>{tags}</small>
        <footer>{e(row["source"])}{until}<br>{e(row["id"])} · 已登记纠错 {row["reports"]} 次</footer></article>""")
    options = "".join(
        f"<option>{e(project)}</option>" for project in sorted({r["project"] for r in active})
    )
    tabs = "".join(
        f'<button data-kind="{k}">{k} · {sum(r["kind"] == k for r in active)}</button>'
        for k in KINDS
    )
    template = Path(__file__).with_name("library.html").read_text(encoding="utf-8")
    from string import Template

    content = Template(template).substitute(
        cards="".join(cards),
        options=options,
        tabs=tabs,
        day=today(),
        count=len(cards),
        rules=sum("when" in r for r in active),
        projects=len({r["project"] for r in active}),
    )
    out = path.parent / "我的业务知识库.html"
    tmp = out.with_suffix(".tmp")
    tmp.write_text(content, encoding="utf-8")
    os.replace(tmp, out)
    return {"snapshot": str(out), "active": len(cards)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        result = main()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if isinstance(result, dict) and (
            result.get("status") == "blocked" or result.get("ok") is False
        ):
            sys.exit(2)
    except (ValueError, OSError, sqlite3.Error) as err:
        print(json.dumps({"error": str(err)}, ensure_ascii=False))
        sys.exit(1)
