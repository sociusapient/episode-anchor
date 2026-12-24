import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import episode_anchor as ea


class EpisodeAnchorTests(unittest.TestCase):
    def setUp(self):
        self.db = ea.init_store(":memory:")
        self.h = ea.add_episode(self.db, "s1", "m1", "user", "hello world", 1700000000000)

    def test_resolve_full_and_prefix(self):
        ep = ea.resolve(self.db, self.h)
        self.assertEqual(ep["session"], "s1")
        self.assertEqual(ep["message"], "m1")
        self.assertEqual(ep["role"], "user")
        self.assertEqual(ep["text"], "hello world")
        self.assertEqual(ea.resolve(self.db, self.h[:12])["hash"], self.h)

    def test_bad_hash_refused(self):
        for bad in ("deadbeefcafe", "xyz", "abc"):
            with self.assertRaises((ValueError, ea.EpisodeError)):
                ea.resolve(self.db, bad)

    def test_append_never_replaces(self):
        out = ea.append_ref("session:s1", self.h)
        self.assertEqual(out, "session:s1#episode:" + self.h)
        self.assertEqual(ea.append_ref("note", self.h), "note #episode:" + self.h)
        self.assertEqual(ea.append_ref(out, self.h), out)
        self.assertEqual(ea.refs(out), [self.h])

    def test_append_refuses_partial(self):
        with self.assertRaises(ValueError):
            ea.append_ref("session:s1", self.h[:12])

    def test_verify_source(self):
        good = ea.verify_source(self.db, "session:s1#episode:" + self.h)
        self.assertTrue(good[0][1])
        bad = ea.verify_source(self.db, "session:s1#episode:deadbeefcafe")
        self.assertFalse(bad[0][1])


if __name__ == "__main__":
    unittest.main()
