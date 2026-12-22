import unittest

from logwise.anomaly import detect
from logwise.cluster import cluster_lines
from logwise.models import LogLine


def mk_cluster(lines):
    return cluster_lines([LogLine(text=t, ts=i) for i, t in enumerate(lines)])


class TestDetect(unittest.TestCase):
    def test_error_spike(self):
        cl = mk_cluster(["error: upstream timeout"] * 15)
        findings = detect(cl)
        self.assertTrue(any(f.kind == "error_spike" for f in findings))

    def test_quiet_logs_no_findings(self):
        cl = mk_cluster(["info: service started", "info: heartbeat ok"])
        self.assertEqual(detect(cl), [])

    def test_new_error_requires_baseline(self):
        cl = mk_cluster(["error: disk full"] * 3)
        # No baseline -> not flagged as new_error
        self.assertFalse(any(f.kind == "new_error" for f in detect(cl)))
        # Baseline that already knows the pattern -> still no new_error
        base = [LogLine(text="error: disk full")]
        self.assertFalse(any(f.kind == "new_error" for f in detect(cl, base)))
        # Unrelated baseline -> new_error fires
        base2 = [LogLine(text="info: all good")]
        self.assertTrue(any(f.kind == "new_error" for f in detect(cl, base2)))

    def test_crash_loop(self):
        lines = []
        for i in range(4):
            lines.append("systemd[1]: nginx.service: Scheduled restart job")
        cl = mk_cluster(lines)
        findings = detect(cl)
        self.assertTrue(any(f.kind == "crash_loop" for f in findings))


if __name__ == "__main__":
    unittest.main()
