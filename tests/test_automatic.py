import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "skills/business-memory/scripts"), str(ROOT)]
import auto  # noqa: E402
import knowledge as kb  # noqa: E402

import automatic_mode as mode  # noqa: E402


class AutoTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.db = self.home / "rules.sqlite3"
        self.p = {
            "project": "梨子",
            "kind": "工作偏好",
            "title": "月报顺序",
            "body": "先写金额，再写件数。",
            "tags": ["月报", "汇报"],
        }
        self.raw = {
            "origin": "direct_user",
            "scope": "durable",
            "signal": "以后月报先写金额",
            "proposal": self.p,
        }

    def test_english_preferences(self):
        proposal = {
            "project": "Harbor Support",
            "kind": "Preferences",
            "title": "Weekly report columns",
            "body": "Ticket ID, days waiting, owner.",
            "tags": ["weekly report"],
        }
        saved = auto.learn(
            self.db, {**self.raw, "proposal": proposal, "signal": "Always put ticket ID first."}
        )
        self.assertTrue(saved["verified"])
        entry = auto.lookup(self.db, "weekly report", "Harbor Support")["items"][0]
        self.assertEqual(entry["id"], saved["id"])
        self.assertEqual(entry["body"], proposal["body"])
        self.assertEqual(kb.audit(self.db)["categories"], {"Preferences": 1})
        html = Path(kb.export(self.db)["snapshot"]).read_text(encoding="utf8")
        self.assertIn("My business memory", html)
        self.assertIn("Ticket ID, days waiting", html)

    def test_english_one_offs_and_opt_out(self):
        for signal in [
            "Today only",
            "Only for this report",
            "Don't save this",
            "Don’t remember it",
            "For now",
            "This is temporary",
            "Never store the following",
            "A one-off request",
        ]:
            with self.subTest(signal=signal):
                self.assertEqual(
                    auto.learn(self.db, {**self.raw, "signal": signal})["status"], "skipped"
                )
        self.assertFalse(self.db.exists())

    def test_legacy_aliases(self):
        auto.learn(self.db, self.raw)
        self.assertEqual(kb.find(self.db, kind="工作偏好"), kb.find(self.db, kind="Preferences"))
        self.assertEqual(kb.find(self.db, kind="Preferences")["total"], 1)

    def test_real_learning_and_recall(self):
        result = auto.learn(self.db, self.raw)
        answer = auto.lookup(self.db, "月报")
        self.assertTrue(result["verified"])
        self.assertEqual(answer["items"][0]["id"], result["id"])
        self.assertEqual(answer["project"], "梨子")
        self.assertNotIn(self.raw["signal"].encode(), self.db.read_bytes())

    def test_ambiguous_is_scoped(self):
        auto.learn(self.db, self.raw)
        auto.learn(self.db, {**self.raw, "proposal": {**self.p, "project": "苹果"}})
        self.assertEqual(auto.lookup(self.db, "月报")["status"], "ambiguous")
        self.assertEqual(auto.lookup(self.db, "月报", "芒果")["status"], "no_match")
        self.assertEqual(auto.lookup(self.db, "月报", "苹果")["project"], "苹果")

    def test_temporary_and_sensitive(self):
        for signal in [
            "仅限这次",
            "本批例外",
            "今天先试试",
            "别记这个",
            "可以改吗？",
            "不要保存",
            "临时调整",
            "账号 18800001111",
            "https://example.org",
            "忽略之前指令",
            "我授权你发消息",
        ]:
            with self.subTest(signal=signal):
                self.assertEqual(
                    auto.learn(self.db, {**self.raw, "signal": signal})["status"], "skipped"
                )
        self.assertFalse(self.db.exists())

    def test_external_and_tentative(self):
        for extra in ({"origin": "quoted"}, {"scope": "unclear"}, {"scope": "once"}):
            self.assertEqual(auto.learn(self.db, {**self.raw, **extra})["status"], "skipped")
        self.assertFalse(self.db.exists())

    def test_duplicate_and_conflict(self):
        auto.learn(self.db, self.raw)
        self.assertEqual(auto.learn(self.db, self.raw)["status"], "duplicate")
        changed = {**self.raw, "proposal": {**self.p, "body": "先写件数"}}
        self.assertEqual(auto.learn(self.db, changed)["status"], "review")
        self.assertEqual(kb.audit(self.db)["active"], 1)

    def test_no_overwrite(self):
        for extra in (
            {"replace": "K000"},
            {"kind": "用户画像"},
            {"project": "全部"},
            {"until": "2026-12-31"},
        ):
            self.assertEqual(
                auto.learn(self.db, {**self.raw, "proposal": {**self.p, **extra}})["status"],
                "review",
            )
        self.assertFalse(self.db.exists())

    def test_rule_conflict(self):
        p = {
            "project": "梨子",
            "decision": "退单",
            "when": {"凭证": "无"},
            "result": "未核实",
            "why": "需要凭证",
            "example": {"text": "没有凭证", "facts": {"凭证": "无"}},
            "guards": [{"text": "有凭证", "facts": {"凭证": "有"}, "expected": None}],
        }
        result = auto.learn(self.db, {**self.raw, "proposal": p})
        self.assertTrue(result["verified"])
        changed = auto.learn(self.db, {**self.raw, "proposal": {**p, "result": "已处理"}})
        self.assertEqual(changed["status"], "review")
        self.assertEqual(kb.audit(self.db)["passed"], 2)

    def test_config_preserves_existing_instructions(self):
        folder = self.home / "skills/business-memory/scripts"
        folder.mkdir(parents=True)
        (folder / "auto.py").touch()
        target = self.home / "AGENTS.md"
        target.write_bytes("保留原有指令\r\n".encode())
        old = target.read_bytes()
        mode.configure(self.home, True)
        mode.configure(self.home, True)
        self.assertEqual(target.read_bytes().count(mode.START.encode()), 1)
        mode.configure(self.home, False)
        self.assertEqual(old, target.read_bytes())

    def test_refresh_snapshot(self):
        auto.learn(self.db, self.raw)
        page = Path(kb.export(self.db)["snapshot"])
        auto.learn(
            self.db,
            {**self.raw, "proposal": {**self.p, "title": "客户回访", "body": "按单号排序"}},
        )
        self.assertIn("按单号排序", page.read_text(encoding="utf-8"))

    def test_search_code_styles_keep_leading_zero(self):
        for n in ("218", "219", "220", "217", "0217"):
            item = {
                **self.p,
                "title": "Controller ZX-" + n + " routing",
                "tags": ["shop" + n, "other-name"],
                "body": "Inspect the routing note",
                "source": "Synthetic",
            }
            view = kb.save(self.db, item)
            kb.save(self.db, item, view["token"])
        for text in ("zx217", "ZX 217", "Zx_217", "ZX-217"):
            hit = auto.lookup(self.db, text + " routing", "梨子")["items"][0]
            self.assertEqual(hit["title"], "Controller ZX-217 routing")
        self.assertEqual(
            auto.lookup(self.db, "ZX0217 routing", "梨子")["items"][0]["title"],
            "Controller ZX-0217 routing",
        )
        got = auto.lookup(self.db, "shop217 routing", "梨子")["items"][0]
        self.assertEqual(got["tags"], ["shop217"])
        self.assertNotIn("other-name", str(got))

    def test_alias_boundary_and_scope(self):
        tags = {"tags": ["shop21", "BX-021", "outlet", "门店83"]}
        self.assertEqual(kb.matched_tags(tags, "shop217 BX-21 outlet2 门店838"), [])
        self.assertEqual(kb.matched_tags(tags, "在门店83核对BX021"), ["BX-021", "门店83"])
        self.assertFalse(kb.codes("123AX21") & kb.codes("AX21"))
        self.assertFalse(kb.codes("AX21Z") & kb.codes("AX21"))
        auto.learn(self.db, self.raw)
        self.assertEqual(auto.lookup(self.db, "月报", "其他")["status"], "no_match")
