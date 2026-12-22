import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "business-memory" / "scripts"
sys.path.insert(0, str(SCRIPT))
import memory as bm  # noqa: E402

SCOPE = {"project": "示例日报", "decision": "指标命名"}
READ = {"分子": "阅读量", "分母": "曝光量"}
CLICK = {"分子": "点击量", "分母": "曝光量"}


def make(condition=None, result="阅读率"):
    condition = READ if condition is None else condition
    return {
        **SCOPE,
        "when": condition,
        "result": result,
        "why": "沿用日报约定",
        "example": {"text": "按本期数据计算指标", "facts": condition},
    }


def guarded():
    return {
        **make(),
        "guards": [
            {"text": "数据不全", "facts": {"分母": "曝光量"}, "expected": None},
            {"text": "点击量口径", "facts": CLICK, "expected": None},
        ],
    }


class MemoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "测试 数据" / "rules.sqlite3"

    def plan(self, p):
        return bm.change(self.path, p)

    def save(self, p):
        return bm.change(self.path, p, self.plan(p)["token"])["id"]

    def ask(self, f, **keys):
        return bm.query(self.path, "recall", observed=f, **{**SCOPE, **keys})

    def test_preview_does_not_write(self):
        self.assertEqual(self.plan(guarded())["checks"]["passed"], 3)
        self.assertEqual(self.ask(READ)["status"], "no_match")
        self.assertFalse(self.path.parent.exists())

    def test_real_hit_has_source_and_reason(self):
        rid = self.save(guarded())
        answer = self.ask({**READ, "渠道": "线上"})
        self.assertEqual(answer["result"], "阅读率")
        self.assertEqual(answer["hits"][0]["id"], rid)
        self.assertEqual(answer["hits"][0]["why"], "沿用日报约定")

    def test_unknown_is_not_false(self):
        self.save(guarded())
        result = self.ask({"分母": "曝光量"})
        self.assertEqual(result["status"], "need_evidence")
        self.assertEqual(result["waiting"][0]["missing"], ["分子"])
        self.assertIsNone(result["result"])
        self.assertEqual(self.ask(CLICK)["status"], "no_match")

    def test_isolation(self):
        self.save(make())
        self.save({**make(result="其他名称"), "project": "其他"})
        self.assertEqual(self.ask(READ, project="其他")["result"], "其他名称")
        self.assertEqual(self.ask(READ, decision="流量评估")["hits"], [])
        self.assertEqual(bm.query(self.path, "catalog", "其他")["decisions"], ["指标命名"])
        self.assertEqual(bm.query(self.path, "catalog", "第三方")["decisions"], [])

    def test_duplicate_and_normalization(self):
        rid = self.save(make())
        report = self.plan(make({"分母": "曝光量 ", "分子": " 阅读量"}))
        self.assertEqual(report["existing"], [rid])
        self.assertNotIn("token", report)

    def test_contradiction_can_overlap_without_shared_fields(self):
        rid = self.save(make())
        plan = self.plan(make({"渠道": "线上"}, "CTR"))
        self.assertIn(rid, plan["conflicts"])
        self.assertNotIn("token", plan)

    def test_compatible_same_result(self):
        rid = self.save(make())
        proposal = make({"分母": "曝光量", "渠道": "线上"})
        self.assertEqual(self.plan(proposal)["same_result_overlap"], [rid])
        self.save(proposal)
        self.assertEqual(len(self.ask({**READ, "渠道": "线上"})["hits"]), 2)

    def test_disjoint_results(self):
        self.save(make())
        self.save(make(CLICK, "CTR"))
        self.assertEqual(self.ask(CLICK)["result"], "CTR")
        self.assertEqual(self.ask(READ)["result"], "阅读率")

    def test_new_rule_must_respect_guard(self):
        rid = self.save(guarded())
        new = make(CLICK, "CTR")
        plan = self.plan(new)
        self.assertEqual(plan["required_revision"], {rid + ".2": "CTR"})
        self.assertNotIn("token", plan)
        self.save({**new, "revise": {rid + ".2": "CTR"}})
        self.assertEqual(bm.query(self.path, "replay", **SCOPE)["passed"], 4)

    def test_overbroad_rule_fails_own_guard(self):
        proposal = {**guarded(), "when": {"分母": "曝光量"}}
        plan = self.plan(proposal)
        self.assertEqual(plan["status"], "blocked")
        self.assertEqual(len(plan["checks"]["changes"]), 2)

    def test_replacement_preserves_history(self):
        rid = self.save(guarded())
        p = {**make(result="阅读占比"), "replace": [rid]}
        self.assertEqual(self.plan(p)["impact"]["changes"][0]["expected"], "阅读率")
        self.assertNotIn("token", self.plan({**p, "revise": {rid + ".0": "误填"}}))
        new = self.save({**p, "revise": {rid + ".0": "阅读占比"}})
        history = bm.query(self.path, "history", **SCOPE)
        self.assertEqual(history["active"], [new])
        self.assertEqual(history["events"][0]["proposal"]["result"], "阅读率")
        self.assertEqual(self.ask(READ)["result"], "阅读占比")

    def test_retire(self):
        rid = self.save(make())
        p = {**SCOPE, "retire": [rid], "why": "旧口径下线"}
        self.assertEqual(self.plan(p)["required_revision"], {rid + ".0": None})
        self.save({**p, "revise": {rid + ".0": None}})
        self.assertEqual(self.ask(READ)["status"], "no_match")
        self.assertEqual(bm.query(self.path, "replay", **SCOPE)["passed"], 1)

    def test_scope_history_invalidates_preview(self):
        p = make()
        token = self.plan(p)["token"]
        self.save(make(CLICK, "CTR"))
        with self.assertRaises(ValueError):
            bm.change(self.path, p, token)
        self.assertIsNone(self.ask(READ)["result"])

    def test_tampering_cannot_create_a_rule(self):
        token = self.plan(make())["token"]
        with self.assertRaises(ValueError):
            bm.change(self.path, make(result="CTR"), token)
        self.assertEqual(self.ask(READ)["status"], "no_match")
        self.assertEqual(bm.query(self.path, "catalog", SCOPE["project"])["decisions"], [])

    def test_concurrent_apply_writes_once(self):
        p = make()
        token = self.plan(p)["token"]

        def run(_):
            try:
                return bm.change(self.path, p, token)["status"]
            except ValueError:
                return "stale"

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(run, range(2)), ["stale", "applied"])
        self.assertEqual(len(bm.query(self.path, "history", **SCOPE)["events"]), 1)

    def test_readback_error_rolls_back(self):
        p = make()
        token = self.plan(p)["token"]
        with patch.object(
            bm, "state", side_effect=[([], {}, {}), sqlite3.DatabaseError("readback")]
        ):
            with self.assertRaises(sqlite3.DatabaseError):
                bm.change(self.path, p, token)
        self.assertEqual(self.ask(READ)["status"], "no_match")

    def test_invalid_proposals(self):
        for p in [
            make({}),
            make({"A": True}),
            {**make(), "extra": 1},
            {**make(), "project": ""},
            {**make(), "when": CLICK},
            {**make(), "replace": ["unknown"]},
            {**make(), "revise": {"bad": None}},
        ]:
            with self.subTest(p=p), self.assertRaises(ValueError):
                self.plan(p)

    def cli(self, *args, payload=""):
        return subprocess.run(
            [sys.executable, str(SCRIPT / "memory.py"), *args],
            input=payload,
            capture_output=True,
            encoding="utf-8",
            timeout=10,
            env={**os.environ, "BUSINESS_MEMORY_HOME": str(self.path.parent)},
        )

    def test_cli_persists_across_processes(self):
        raw = json.dumps(guarded(), ensure_ascii=False)
        token = json.loads(self.cli("preview", payload=raw).stdout)["token"]
        self.assertEqual(self.cli("apply", "--token", token, payload=raw).returncode, 0)
        result = self.cli(
            "recall",
            "--project",
            "示例日报",
            "--decision",
            "指标命名",
            "--fact",
            "分子=阅读量",
            "--fact",
            "分母=曝光量",
        )
        self.assertEqual(json.loads(result.stdout)["result"], "阅读率")

    def test_duplicate_keys(self):
        result = self.cli("preview", payload='{"project":"A","project":"B"}')
        self.assertEqual(result.returncode, 1)
        self.assertIn("Duplicate field", result.stdout)
        self.assertFalse(self.path.exists())

    def test_demo_is_isolated(self):
        result = self.cli("demo")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("2/2", result.stdout)
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
