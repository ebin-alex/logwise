import unittest

from logwise.cluster import cluster_lines, fingerprint, severity_of
from logwise.models import LogLine


class TestFingerprint(unittest.TestCase):
    def test_same_pattern_different_values_cluster_together(self):
        a = "2026-12-22T10:01:02.123Z nginx: connection refused from 10.1.2.3 pid=451"
        b = "Dec 22 10:01:05 nginx: connection refused from 192.168.0.9 pid=9182"
        self.assertEqual(fingerprint(a), fingerprint(b))

    def test_different_messages_differ(self):
        a = "error: disk full on /var"
        b = "error: service nginx failed"
        self.assertNotEqual(fingerprint(a), fingerprint(b))

    def test_uuid_and_hex_normalized(self):
        a = "req id=3f2b1a44-9c8d-4e1f-8a2b-77e0c1d2e3f4 sha=abcdef1234567890 done"
        b = "req id=11111111-2222-3333-4444-555555555555 sha=0123456789abcdef done"
        self.assertEqual(fingerprint(a), fingerprint(b))


class TestClustering(unittest.TestCase):
    def test_counts_and_order(self):
        lines = [LogLine(text=f"error timeout to 10.0.0.{i}", ts=i) for i in range(30)]
        lines += [LogLine(text="warn slow query", ts=99)]
        cl = cluster_lines(lines)
        self.assertEqual(cl[0].count, 30)
        self.assertEqual(len(cl), 2)

    def test_severity(self):
        self.assertGreaterEqual(severity_of("CRITICAL: database corrupt"), 3)
        self.assertGreaterEqual(severity_of("error connection refused"), 2)
        self.assertGreaterEqual(severity_of("warning: retrying"), 1)
        self.assertEqual(severity_of("user logged in"), 0)


if __name__ == "__main__":
    unittest.main()
