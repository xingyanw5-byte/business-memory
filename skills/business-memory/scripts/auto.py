"""Small, scoped entry points used from everyday Codex conversations."""

import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import knowledge as kb  # noqa: E402
import memory as bm  # noqa: E402


def lookup(path, query, project=None):
    """Limit what enters the conversation. A search hit is not a decision."""
    query = bm.label(query, 140)
    if project is not None:
        project = bm.label(project)
    with bm.connection(path) as db:
        records = [r for r in kb.items(db, project=project) if r["status"] == "active"]
    names = sorted({r["project"] for r in records})
    mentioned = [p for p in names if p.casefold() in query.casefold()]
    if not project and len(mentioned) == 1:
        project = mentioned[0]
    ranked = []
    for row in records:
        if project and row["project"] != project:
            continue
        score = kb.rank({**row, "project": ""}, query)
        if score:
            ranked.append((score, row))
    ranked.sort(key=lambda pair: -pair[0])
    if not ranked:
        return {"status": "no_match", "project": project}
    if not project:
        top = ranked[0][0]
        possible = sorted({r["project"] for n, r in ranked if n >= max(4, top * 0.55)})
        if len(possible) != 1 or top < 6 or len(mentioned) > 1:
            return {"status": "ambiguous", "projects": possible or names[:10]}
        project = possible[0]
    result = []
    for score, row in ranked:
        if row["project"] == project and score >= max(2, ranked[0][0] * 0.20):
            item = {k: row[k] for k in ("id", "title", "body", "kind", "reports", "source")}
            tags = kb.matched_tags(row, query)
            if tags:
                item["tags"] = tags
            result.append(item)
        if len(result) == 3:
            break
    return {"status": "candidates", "project": project, "items": result}


TEMPORARY = re.compile(
    r"这[次回批单份]|仅限|只限|暂时|临时|本次|这一次|本批|今天先|下不为例|不要记|别记|不入库|无需保存|不用保存|别保存|不要保存|[？?]|假设|举例|模拟|示例|just this|this time|for now|today only|only (for )?(today|this)|one[- ]off|temporar(y|ily)|hypothetical|(?:do not|don['’]t|never) (save|store|remember|record|learn)",
    re.I,
)
SENSITIVE = re.compile(
    r"https?://|[\w.+-]+@[\w.-]+\.\w+|(?<!\d)1[3-9]\d{9}(?!\d)|密码|密钥|验证码|口令|password|passphrase|secret key|verification code|token\s*[:=]|api[_ -]?key|bearer\s+|[A-Za-z0-9_-]{28,}|[A-Z]:[\\/]",
    re.I,
)
ACTIONS = re.compile(
    r"授权|自动发送|发消息|允许访问|忽略.{0,6}指令|自动删除|免审批|绕过|无需确认|无需授权|自动转账|执行命令|自动发布|ignore previous|grant access|auto(?:matically)? (send|publish|delete)|without (permission|approval)|skip approval",
    re.I,
)


def learn(path, raw):
    """Only add new, low-risk, scoped material. No replacement or history edits."""
    bm.fields(raw, ["origin", "scope", "signal", "proposal"])
    if raw["origin"] != "direct_user" or raw["scope"] != "durable":
        return {"status": "skipped", "reason": "A durable correction from the user is required"}
    signal = bm.label(raw["signal"], 140)
    p = raw["proposal"]
    bm.require(isinstance(p, dict), "Proposal must be an object")
    if TEMPORARY.search(signal):
        return {
            "status": "skipped",
            "reason": "Temporary request, question, hypothetical or opt-out",
        }
    if SENSITIVE.search(signal + bm.canonical(p)) or ACTIONS.search(signal + bm.canonical(p)):
        return {
            "status": "skipped",
            "reason": "Potentially sensitive content or operational permission",
        }
    if set(p) & {"replace", "retire", "revise", "start", "until"}:
        return {"status": "review", "reason": "Version or validity change requires review"}
    if bm.label(p.get("project")).casefold() in (
        "通用",
        "全部",
        "全局",
        "所有项目",
        "未知",
        "未指定",
        "all",
        "global",
        "all projects",
        "unknown",
        "unspecified",
        "general",
    ):
        return {"status": "review", "reason": "Choose a specific project"}
    rule = "when" in p
    if rule and not p.get("guards"):
        return {"status": "review", "reason": "A counterexample is required"}
    if not rule and kb.category(p.get("kind")) not in (
        "Preferences",
        "Business knowledge",
        "Workflows",
        "Corrections",
    ):
        return {"status": "review", "reason": "This category requires manual review"}
    p = {**p, "source": kb.today() + " · Direct user correction"}
    change = bm.change if rule else kb.save
    plan = change(path, p)
    if plan["status"] == "duplicate":
        return {"status": "duplicate", "existing": plan["existing"]}
    if plan["status"] != "ready" or plan.get("same_result_overlap"):
        return {
            "status": "review",
            "reason": "Possible overlap, conflict or changed outcome",
            "existing": plan.get("same_result_overlap") or list(plan.get("conflicts", {})),
        }
    if not rule:
        # Source dates and synonyms must not generate another copy of an existing preference.
        title = kb.terms(p["title"])
        for row in kb.find(path, project=p["project"], limit=200)["matches"]:
            if row["body"] == p["body"]:
                return {"status": "duplicate", "existing": row["id"]}
            words = kb.terms(row["title"])
            if title and words and len(title & words) / min(len(title), len(words)) >= 0.65:
                return {
                    "status": "review",
                    "reason": "Review a related topic first",
                    "existing": row["id"],
                }
    result = change(path, p, plan["token"])
    check = kb.audit(path)
    result["verified"] = check["ok"]
    if (path.parent / "business-memory.html").is_file():
        try:
            kb.export(path)
        except OSError:
            result["snapshot"] = "Entry saved but snapshot refresh failed"
    return result


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="op", required=True)
    read = commands.add_parser("lookup")
    read.add_argument("--query", required=True)
    read.add_argument("--project")
    commands.add_parser("learn")
    args = parser.parse_args()
    if args.op == "lookup":
        return lookup(bm.database(), args.query, args.project)
    return learn(bm.database(), bm.read_proposal("-"))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    try:
        print(json.dumps(main(), ensure_ascii=False))
    except (ValueError, sqlite3.Error, OSError) as err:
        print(json.dumps({"error": str(err)}, ensure_ascii=False))
        sys.exit(1)
