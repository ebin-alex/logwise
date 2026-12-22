import unittest

from logwise.config import load
from logwise.models import Triage
from logwise.runbook import save, search, format_records


class TestConfig(unittest.TestCase):
    def test_defaults_load(self):
        cfg = load()
        self.assertEqual(cfg.model, "qwen2.5-coder:3b")
        self.assertTrue(cfg.notify_desktop)


class TestRunbook(unittest.TestCase):
    def test_save_and_search_roundtrip(self):
        t = Triage(source="test.service", window="1 hour ago",
                   findings=[], top_clusters=[],
                   ai={"summary": "test triage", "severity": "low"})
        save(t)
        hits = search("test triage")
        self.assertTrue(any("test.service" in h["source"] for h in hits))
        self.assertIn("[", format_records(hits[:1]))


if __name__ == "__main__":
    unittest.main()
