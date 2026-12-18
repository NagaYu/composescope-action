"""Free tier, mode scan: selection, byte identity with the public CLI, exit codes, isolation from the input tree."""
import json
import os
import shutil
import unittest

import harness as H


class Scan(unittest.TestCase):
    def setUp(self):
        self.e = H.Env()
        self.e.licence("")   # FREE_UNCONFIGURED in this build

    def tearDown(self):
        self.e.close()

    def test_reports_are_the_public_cli_bytes(self):
        H.write(self.e.ws, "compose.yml", H.K19)
        H.write(self.e.ws, ".env", H.K19_DOTENV)
        H.write(self.e.ws, "svc/docker-compose.yaml", H.PLAIN)
        rc, out, _, _ = self.e.scan(podman="1.3.0")
        self.assertEqual(rc, 1)
        paths = out["report-paths"].split("\n")
        self.assertEqual(len(paths), 2)
        for p, rel in zip(paths, ("compose.yml", "svc/docker-compose.yaml")):
            code, ref = H.reference(self.e.ws, rel, "--podman", "1.3.0")
            self.assertEqual(H.read_bytes(p), ref, rel)
        self.assertEqual(out["differs-count"], "1")
        self.assertEqual(out["finding-count"], "1")
        self.assertEqual(out["licence-state"], "FREE_UNCONFIGURED")
        self.assertEqual(out["sarif-path"], "")
        idx = H.load(os.path.join(self.e.out_dir(), "reports", "index.json"))
        self.assertEqual([f["path"] for f in idx["files"]], ["compose.yml", "svc/docker-compose.yaml"])

    def test_options_reach_the_cli(self):
        H.write(self.e.ws, "compose.yml", H.K19)
        H.write(self.e.ws, ".env", H.K19_DOTENV)
        rc, out, _, _ = self.e.scan(podman="1.3.0", no_dotenv="true", env="FOO=set\nTAG=1", profiles="debug")
        code, ref = H.reference(self.e.ws, "compose.yml", "--podman", "1.3.0", "--env", "FOO=set", "--env",
                                "TAG=1", "--profile", "debug", "--no-dotenv")
        self.assertEqual(H.read_bytes(out["report-paths"]), ref)
        self.assertEqual(rc, code)

    def test_no_difference_exits_0(self):
        H.write(self.e.ws, "compose.yaml", H.PLAIN)
        rc, out, _, _ = self.e.scan()
        self.assertEqual((rc, out["exit-code"], out["differs-count"]), (0, "0", "0"))

    def test_cannot_decide_warn_and_fail(self):
        H.write(self.e.ws, "compose.yaml", H.UNDECIDABLE)
        rc, out, stdout, _ = self.e.scan()
        self.assertEqual(rc, 0)
        self.assertEqual(out["undecidable-count"], "1")
        self.assertIn("::warning", stdout)
        rc, _, _, _ = self.e.scan(cannot_decide="fail")
        self.assertEqual(rc, 3)

    def test_heaviest_code(self):
        H.write(self.e.ws, "a/compose.yaml", H.UNDECIDABLE)
        H.write(self.e.ws, "b/compose.yml", H.K19)
        H.write(self.e.ws, "b/.env", H.K19_DOTENV)
        rc, _, _, _ = self.e.scan(podman="1.3.0", cannot_decide="fail")
        self.assertEqual(rc, 1)   # 2 > 1 > 3 > 0

    def test_discovery_rules(self):
        for rel in ("compose.yaml", "x/compose.yml", "x/y/docker-compose.yml", ".devcontainer/docker-compose.yml",
                    "Compose.yaml", "compose.override.yaml", "node_modules/p/compose.yml", ".git/compose.yml",
                    "deploy/compose.prod.yml"):
            H.write(self.e.ws, rel, H.PLAIN)
        rc, out, _, _ = self.e.scan()
        idx = H.load(os.path.join(self.e.out_dir(), "reports", "index.json"))
        self.assertEqual([f["path"] for f in idx["files"]],
                         [".devcontainer/docker-compose.yml", "compose.yaml", "x/compose.yml",
                          "x/y/docker-compose.yml"])

    def test_symlinks_are_not_followed(self):
        outside = os.path.join(self.e.root, "outside")
        H.write(outside, "compose.yml", H.PLAIN)
        os.symlink(outside, os.path.join(self.e.ws, "linked"))
        os.symlink(os.path.join(outside, "compose.yml"), os.path.join(self.e.ws, "compose.yml"))
        rc, out, _, _ = self.e.scan()
        self.assertEqual(out["report-paths"], "")
        rc, out, _, _ = self.e.scan(files="compose.yml")
        self.assertEqual(rc, 2)

    def test_files_input_errors(self):
        H.write(self.e.ws, "compose.yml", H.PLAIN)
        for bad in ("/etc/compose.yml", "../compose.yml", "a\\b.yml", "compose.yml\ncompose.yml"):
            rc, out, stdout, _ = self.e.scan(files=bad)
            self.assertEqual(rc, 2, bad)
            self.assertIn("invalid input", stdout)
            self.assertEqual(out["report-paths"], "")
        rc, out, _, _ = self.e.scan(files="missing.yml\ncompose.yml")
        self.assertEqual(rc, 2)
        self.assertEqual(len(out["report-paths"].split("\n")), 1)
        rc, _, _, _ = self.e.scan(files="missing.yml", on_input_error="warn")
        self.assertEqual(rc, 0)

    def test_files_order_and_other_names(self):
        H.write(self.e.ws, "deploy/compose.prod.yml", H.PLAIN)
        H.write(self.e.ws, "compose.yml", H.PLAIN)
        rc, out, _, _ = self.e.scan(files="deploy/compose.prod.yml\ncompose.yml\n")
        idx = H.load(os.path.join(self.e.out_dir(), "reports", "index.json"))
        self.assertEqual([f["path"] for f in idx["files"]], ["deploy/compose.prod.yml", "compose.yml"])

    def test_bad_input_values(self):
        H.write(self.e.ws, "compose.yml", H.PLAIN)
        for k, v in (("podman", "1.4.0"), ("mode", "Scan"), ("cannot_decide", "error"), ("env", "1BAD=x"),
                     ("env", "NOEQUALS"), ("path", "../elsewhere")):
            rc, _, stdout, _ = self.e.scan(**{k: v})
            self.assertEqual(rc, 2, (k, v))

    def test_planted_modules_are_not_imported(self):
        H.write(self.e.ws, "compose.yml", H.PLAIN)
        boom = "raise SystemExit('planted module imported')\n"
        for rel in ("yaml.py", "json.py", "composescope/__init__.py", "composescope/cli.py", "hashlib.py",
                    "sitecustomize.py"):
            H.write(self.e.ws, rel, boom)
        rc, out, _, _ = self.e.scan()
        self.assertEqual(rc, 0)
        self.assertEqual(out["report-paths"].count("\n"), 0)
        self.assertTrue(out["report-paths"].endswith("1.json"))

    def test_no_pyc_written(self):
        H.write(self.e.ws, "compose.yml", H.PLAIN)
        self.e.scan()
        for top in (self.e.ws, H.VENDOR):
            for dp, dn, fn in os.walk(top):
                self.assertNotIn("__pycache__", dn, dp)

    def test_report_only_free_diff_and_org(self):
        H.write(self.e.ws, "compose.yml", H.K19)
        H.write(self.e.ws, ".env", H.K19_DOTENV)
        for mode in ("diff", "org"):
            rc, out, _, _ = self.e.scan(podman="1.3.0", mode=mode, base_path="base", repos="x")
            self.assertEqual(rc, 0, mode)
            self.assertEqual(out["diff-path"], "")
            self.assertEqual(out["org-path"], "")
            self.assertIn("report-only", self.e.summary())

    def test_paid_files_of_an_earlier_run_are_removed(self):
        H.write(self.e.ws, "compose.yml", H.PLAIN)
        od = self.e.out_dir()
        os.makedirs(os.path.join(od, "reports"), exist_ok=True)
        for n in ("composescope.sarif", "junit.xml", "composescope-diff.json", "reports/7.json", "keep.txt"):
            H.write(od, n, "x")
        self.e.scan()
        self.assertEqual(sorted(os.listdir(od)), ["keep.txt", "reports"])
        self.assertEqual(sorted(os.listdir(os.path.join(od, "reports"))), ["1.json", "index.json"])

    def test_summary_escapes_file_text(self):
        H.write(self.e.ws, "compose.yml", H.K19.replace("FOO", "FOO_<b>x</b>"))
        H.write(self.e.ws, ".env", "FOO_<b>x</b>=1\n")
        self.e.scan(podman="1.3.0")
        self.assertNotIn("<b>", self.e.summary())

    def test_vendor_mismatch_stops_before_the_detector(self):
        H.write(self.e.ws, "compose.yml", H.PLAIN)
        target = os.path.join(H.VENDOR, "composescope", "rules.py")
        backup = target + ".bak-test"
        shutil.copy2(target, backup)
        try:
            with open(target, "ab") as fh:
                fh.write(b"\n")
            rc, out, stdout, _ = self.e.scan()
            self.assertEqual(rc, 2)
            self.assertEqual(out["report-paths"], "")
            self.assertIn("sha256 differs: composescope/rules.py", stdout)
        finally:
            shutil.move(backup, target)


if __name__ == "__main__":
    unittest.main()
