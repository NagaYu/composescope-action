"""Paid tier (licence.json written as PAID_VERIFIED, as the licence step would): SARIF, JUnit, diff and org."""
import os
import unittest
import xml.etree.ElementTree as ET

import harness as H


class Paid(unittest.TestCase):
    def setUp(self):
        self.e = H.Env()
        self.e.write_licence("PAID_VERIFIED", expires_at="2099-01-01T00:00:00Z")

    def tearDown(self):
        self.e.close()

    def k19(self, root):
        H.write(self.e.ws, root + "compose.yml", H.K19)
        H.write(self.e.ws, root + ".env", H.K19_DOTENV)

    def test_scan_adds_sarif_and_junit_and_keeps_the_reports(self):
        self.k19("")
        rc, out, _, _ = self.e.scan("paid", podman="1.3.0")
        self.assertEqual((rc, out["licence-state"]), (1, "PAID_VERIFIED"))
        s = H.load(out["sarif-path"])
        self.assertEqual(s["version"], "2.1.0")
        res = s["runs"][0]["results"]
        self.assertEqual([r["ruleId"] for r in res], ["K19.env_passthrough_dotenv"])
        loc = res[0]["locations"][0]["physicalLocation"]
        self.assertEqual((loc["artifactLocation"]["uri"], loc["region"]["startLine"]), ("compose.yml", 5))
        self.assertEqual(s["runs"][0]["tool"]["driver"]["version"], "0.5.0")
        j = ET.parse(out["junit-path"]).getroot()
        self.assertEqual(j.get("failures"), "1")
        code, ref = H.reference(self.e.ws, "compose.yml", "--podman", "1.3.0")
        self.assertEqual(H.read_bytes(out["report-paths"]), ref)   # the licence never changes the report

    def test_free_and_paid_reports_are_identical(self):
        self.k19("")
        _, paid, _, _ = self.e.scan("paid", podman="1.3.0")
        a = H.read_bytes(paid["report-paths"])
        self.e.write_licence("FREE_NO_KEY")
        _, free, _, _ = self.e.scan("free", podman="1.3.0")
        self.assertEqual(H.read_bytes(free["report-paths"]), a)
        self.assertEqual(free["sarif-path"], "")
        self.assertFalse(os.path.exists(os.path.join(self.e.out_dir(), "composescope.sarif")))

    def test_diff_new_difference_fails(self):
        H.write(self.e.ws, "base/compose.yml", H.PLAIN)
        self.k19("head/")
        rc, out, stdout, _ = self.e.scan("paid", mode="diff", base_path="base", head_path="head", podman="1.3.0")
        self.assertEqual((rc, out["gate"], out["new-difference-count"]), (1, "fail", "1"))
        d = H.load(out["diff-path"])
        self.assertEqual(d["schema"], "composescope.diff/v1")
        self.assertEqual(d["files"][0]["verdict"], {"base": "no_diff", "head": "diff"})
        s = H.load(out["sarif-path"])
        self.assertEqual([r["baselineState"] for r in s["runs"][0]["results"]], ["new"])
        self.assertIn("::error file=head/compose.yml", stdout)

    def test_diff_moved_lines_are_not_new(self):
        self.k19("base/")
        H.write(self.e.ws, "head/compose.yml", H.K19_MOVED)
        H.write(self.e.ws, "head/.env", H.K19_DOTENV)
        rc, out, _, _ = self.e.scan("paid", mode="diff", base_path="base", head_path="head", podman="1.3.0")
        self.assertEqual((rc, out["gate"], out["new-difference-count"]), (0, "pass", "0"))
        s = H.load(out["sarif-path"])
        self.assertEqual([r["baselineState"] for r in s["runs"][0]["results"]], ["unchanged"])

    def test_diff_resolved_passes_and_none_never_fails(self):
        self.k19("base/")
        H.write(self.e.ws, "head/compose.yml", H.PLAIN)
        rc, out, _, _ = self.e.scan("paid", mode="diff", base_path="base", head_path="head", podman="1.3.0")
        self.assertEqual((rc, out["gate"]), (0, "pass"))
        self.assertEqual(H.load(out["diff-path"])["resolved_count"], 1)
        self.k19("head/")
        H.write(self.e.ws, "base/compose.yml", H.PLAIN)
        rc, out, _, _ = self.e.scan("paid", mode="diff", base_path="base", head_path="head", podman="1.3.0",
                                    fail_on="none")
        self.assertEqual((rc, out["gate"]), (0, "pass"))

    def test_diff_became_undecidable(self):
        H.write(self.e.ws, "base/compose.yml", H.PLAIN)
        H.write(self.e.ws, "head/compose.yml", H.UNDECIDABLE)
        rc, out, _, _ = self.e.scan("paid", mode="diff", base_path="base", head_path="head")
        self.assertEqual(rc, 0)
        rc, out, _, _ = self.e.scan("paid", mode="diff", base_path="base", head_path="head",
                                    fail_on_cannot_decide="true")
        self.assertEqual((rc, out["gate"]), (1, "fail"))

    def test_diff_added_and_removed_files(self):
        H.write(self.e.ws, "base/old/compose.yml", H.PLAIN)
        self.k19("head/new/")
        rc, out, _, _ = self.e.scan("paid", mode="diff", base_path="base", head_path="head", podman="1.3.0")
        d = H.load(out["diff-path"])
        self.assertEqual({f["path"]: f["status"] for f in d["files"]},
                         {"new/compose.yml": "added", "old/compose.yml": "removed"})
        self.assertEqual(rc, 1)

    def test_diff_input_errors(self):
        H.write(self.e.ws, "head/compose.yml", H.PLAIN)
        os.makedirs(os.path.join(self.e.ws, "head", "inner"))
        for kw in ({"head_path": "head"}, {"base_path": "head", "head_path": "head"},
                   {"base_path": "head/inner", "head_path": "head"}, {"base_path": "nope", "head_path": "head"},
                   {"base_path": "head/inner", "head_path": "head", "fail_on": "loosening"}):
            rc, _, _, _ = self.e.scan("paid", mode="diff", **kw)
            self.assertEqual(rc, 2, kw)

    def test_org(self):
        self.k19("repos/a/")
        H.write(self.e.ws, "repos/b/compose.yaml", H.PLAIN)
        os.makedirs(os.path.join(self.e.ws, "repos", "empty"))
        H.write(self.e.ws, "list.txt", "# comment\nrepos/b\nrepos/missing\n")
        rc, out, _, _ = self.e.scan("paid", mode="org", repos="repos/a\nrepos/empty\n/abs\nrepos/a",
                                    repos_file="list.txt", podman="1.3.0")
        self.assertEqual((rc, out["gate"]), (0, "pass"))
        o = H.load(out["org-path"])
        self.assertEqual([r["path"] for r in o["repos"]], ["repos/a", "repos/b"])
        self.assertEqual(sorted((s["path"], s["reason"]) for s in o["skipped"]),
                         [("/abs", "absolute-path"), ("repos/a", "duplicate"), ("repos/empty", "no-file"),
                          ("repos/missing", "not-a-directory")])
        rc, out, _, _ = self.e.scan("paid", mode="org", repos="repos/a\nrepos/b", fail_on="differs", podman="1.3.0")
        self.assertEqual((rc, out["gate"]), (1, "fail"))
        rc, _, _, _ = self.e.scan("paid", mode="org", repos="repos\nrepos/a")
        self.assertEqual(rc, 2)   # nested
        rc, out, _, _ = self.e.scan("paid", mode="org", repos="repos/a\nrepos/b", max_repos="1", podman="1.3.0")
        self.assertEqual([s["reason"] for s in H.load(out["org-path"])["skipped"]], ["over-max-repos"])

    def test_licence_loss_fail(self):
        H.write(self.e.ws, "compose.yml", H.PLAIN)
        self.e.write_licence("FREE_EXPIRED")
        rc, _, _, _ = self.e.scan("free")
        self.assertEqual(rc, 0)
        rc, _, _, _ = self.e.scan("free", on_licence_loss="fail")
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
