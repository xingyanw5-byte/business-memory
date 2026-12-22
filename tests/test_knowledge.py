import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/business-memory/scripts"))
import knowledge as kb  # noqa: E402
import memory as bm  # noqa: E402


class LibraryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = Path(folder.name) / "rules.sqlite3"
        self.p = {
            "project": "新项目",
            "kind": "工作偏好",
            "title": "汇报方式",
            "source": "已确认",
            "body": "按周汇总",
            "tags": ["摘要", "表格"],
        }
        self.rule = {
            "project": "新项目",
            "decision": "结算",
            "when": {"回执": "仅提交"},
            "result": "待确认",
            "why": "未收款",
            "example": {"text": "请求已提交", "facts": {"回执": "仅提交"}},
            "source": "口径A",
            "tags": ["付款凭证"],
        }

    def add(self, proposal=None):
        p = proposal or self.p
        return kb.save(self.db, p, kb.save(self.db, p)["token"])["id"]

    def rule_id(self):
        return bm.change(self.db, self.rule, bm.change(self.db, self.rule)["token"])["id"]

    def test_all_english_categories(self):
        for kind in kb.KINDS:
            self.add({**self.p, "title": kind, "kind": kind})
        self.assertEqual(kb.audit(self.db)["categories"], dict.fromkeys(kb.KINDS, 1))

    def test_no_personal_data_on_start(self):
        self.assertEqual(kb.audit(self.db)["active"], 0)
        self.assertEqual(kb.find(self.db)["matches"], [])
        self.assertEqual(kb.save(self.db, self.p)["status"], "ready")
        self.assertFalse(self.db.exists())

    def test_duplicate_title_protection(self):
        self.add()
        self.assertEqual(kb.save(self.db, self.p)["status"], "duplicate")
        self.assertEqual(kb.save(self.db, {**self.p, "body": "按日"})["status"], "blocked")

    def test_isolated_lookup(self):
        self.add()
        self.add({**self.p, "project": "另一个"})
        self.assertEqual(kb.find(self.db, "表格", "另一个")["total"], 1)
        self.assertEqual(kb.find(self.db, "摘要", "未知")["total"], 0)

    def test_invalid_dates_and_fields(self):
        for edits in [
            {"kind": "随便"},
            {"start": "2027-02-29"},
            {"until": False},
            {"tags": "abc"},
            {"start": "2027-01-01", "until": "2026-01-01"},
            {"project": ""},
        ]:
            with self.subTest(edits=edits), self.assertRaises(ValueError):
                kb.save(self.db, {**self.p, **edits})

    def test_expiry_inclusive_no_resurrection(self):
        old = self.add()
        with patch.object(kb, "today", return_value="2030-01-03"):
            self.add(
                {
                    **self.p,
                    "replace": old,
                    "body": "按日",
                    "start": "2030-01-03",
                    "until": "2030-01-03",
                }
            )
            self.assertEqual(kb.audit(self.db)["active"], 1)
        with patch.object(kb, "today", return_value="2030-01-04"):
            self.assertEqual(kb.find(self.db)["total"], 0)
            self.assertEqual(
                kb.find(self.db, include_inactive=True)["matches"][0]["status"], "expired"
            )

    def test_future_does_not_replace_active(self):
        old = self.add()
        with self.assertRaises(ValueError):
            self.add({**self.p, "replace": old, "start": "2099-04-01"})
        self.assertEqual(kb.audit(self.db)["active"], 1)

    def test_archived_separate_from_expired(self):
        old = self.add()
        self.add({**self.p, "body": "双周", "replace": old})
        info = kb.audit(self.db)
        self.assertEqual((info["active"], info["inactive"], info["archived_versions"]), (1, 0, 1))
        self.assertEqual(kb.find(self.db, include_inactive=True)["total"], 1)

    def test_timeline_and_retire(self):
        old = self.add()
        new = self.add({**self.p, "replace": old, "body": "按月"})
        ev = self.add({"retire": new, "reason": "停止"})
        self.assertEqual([r["id"] for r in kb.timeline(self.db, new)], [old, new, ev])
        self.assertEqual(kb.audit(self.db)["active"], 0)

    def test_cannot_replace_across_projects(self):
        old = self.add()
        with self.assertRaises(ValueError):
            self.add({**self.p, "replace": old, "project": "其他"})

    def test_stale_and_changed_tokens(self):
        token = kb.save(self.db, self.p)["token"]
        self.add({**self.p, "title": "新增"})
        with self.assertRaises(ValueError):
            kb.save(self.db, self.p, token)

    def test_rule_and_article_unified(self):
        self.add()
        rid = self.rule_id()
        stats = kb.audit(self.db)
        self.assertEqual((stats["active"], stats["rules"], stats["passed"]), (2, 1, 1))
        self.assertEqual(kb.find(self.db, "付款凭证")["matches"][0]["id"], rid)
        self.assertEqual(kb.find(self.db, kind="工作偏好")["total"], 1)

    def test_feedback_across_sessions(self):
        rid = self.rule_id()
        self.assertTrue(kb.report(self.db, rid, "case1")["added"])
        self.assertFalse(kb.report(self.db, rid, "case1")["added"])
        kb.report(self.db, rid, "case2")
        self.assertEqual(kb.find(self.db)["matches"][0]["reports"], 2)
        with self.assertRaises(ValueError):
            kb.report(self.db, "unknown", "case3")

    def test_real_backup_opens(self):
        self.rule_id()
        self.add()
        backup = Path(kb.backup(self.db)["backup"])
        self.assertEqual(kb.audit(self.db), kb.audit(backup))
        self.add({**self.p, "title": "新增"})
        self.assertEqual(kb.audit(backup)["active"], 2)

    def test_export_escapes_input(self):
        self.add({**self.p, "tags": ["<img src=x>"], "body": "<script>oops()</script>"})
        self.add({**self.p, "title": "不应出现", "until": "2000-01-01"})
        html = Path(kb.export(self.db)["snapshot"]).read_text(encoding="utf8")
        self.assertNotIn("<img src=x>", html)
        self.assertNotIn("<script>oops()", html)
        self.assertNotIn("不应出现", html)
        self.assertIn("&lt;script&gt;", html)

    def test_v1_without_new_fields(self):
        p = {k: v for k, v in self.rule.items() if k not in ("tags", "source")}
        bm.change(self.db, p, bm.change(self.db, p)["token"])
        self.assertEqual(kb.audit(self.db)["rules"], 1)
        self.assertEqual(kb.find(self.db, "结算")["matches"][0]["source"], "Saved rule")
