"""vendor/: the MANIFEST check, its strictness, and a byte-identical rebuild from the public repository's commit."""
import importlib.util
import json
import os
import shutil
import subprocess
import tempfile
import unittest

import harness as H

from wrapper import vendor_check

TOOLS = os.path.join(H.ACTION, "tools", "build_vendor.py")
PUBLIC = os.environ.get("COMPOSESCOPE_PUBLIC_CLONE") or os.path.join(os.path.dirname(os.path.dirname(H.ACTION)),
                                                                     "ComposeScope-public")
YAML_FROM = os.environ.get("ISOCHECK_ACTION_YAML") or os.path.join(os.path.dirname(os.path.dirname(H.ACTION)),
                                                                   "isocheck-action", "vendor", "yaml")


def _build_module():
    spec = importlib.util.spec_from_file_location("build_vendor", TOOLS)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class Manifest(unittest.TestCase):
    def test_bundle_matches(self):
        self.assertEqual(vendor_check.check(H.VENDOR), [])

    def test_manifest_records_the_public_release(self):
        m = H.load(os.path.join(H.VENDOR, "MANIFEST.json"))
        b = _build_module()
        self.assertEqual(m["schema"], "composescope.vendor-manifest/v1")
        self.assertEqual(m["public_release"]["commit"], b.PUBLIC_COMMIT)
        self.assertEqual(m["public_release"]["composescope_tree"], b.PUBLIC_TREE)
        self.assertEqual(m["detector"], {"name": "composescope", "version": "0.4.0"})
        paths = [f["path"] for f in m["files"]]
        self.assertEqual(len([p for p in paths if p.startswith("composescope/")]), 12)
        self.assertEqual(len([p for p in paths if p.startswith("yaml/")]), 18)
        self.assertIn("LICENSE", paths)

    def _tampered(self, fn):
        d = tempfile.mkdtemp()
        try:
            v = os.path.join(d, "vendor")
            shutil.copytree(H.VENDOR, v)
            fn(v)
            return vendor_check.check(v)
        finally:
            shutil.rmtree(d)

    def test_tampering_is_caught(self):
        def append(v):
            with open(os.path.join(v, "composescope", "core.py"), "ab") as fh:
                fh.write(b"#")
        def extra(v):
            H.write(v, "composescope/extra.py", "")
        def pyc(v):
            H.write(v, "composescope/__pycache__/core.cpython-312.pyc", "")
        def remove(v):
            os.remove(os.path.join(v, "yaml", "scanner.py"))
        def pack(v):
            p = os.path.join(v, "composescope", "packs", "podman-compose-1.6.0.json")
            data = H.read_bytes(p)
            with open(p, "wb") as fh:
                fh.write(data.replace(b"1.6.0", b"1.6.1", 1))
        for fn in (append, extra, pyc, remove, pack):
            self.assertTrue(self._tampered(fn), fn.__name__)


@unittest.skipUnless(os.path.isdir(os.path.join(PUBLIC, ".git")) and os.path.isdir(YAML_FROM),
                     "needs a clone of NagaYu/composescope and the IsoCheck Action's vendor/yaml")
class Rebuild(unittest.TestCase):
    def test_rebuild_is_byte_identical(self):
        d = tempfile.mkdtemp()
        try:
            v = os.path.join(d, "vendor")
            os.makedirs(v)
            subprocess.run(["python3", "-B", TOOLS, "--public", PUBLIC, "--yaml-from", YAML_FROM, "--vendor", v],
                           check=True, stdout=subprocess.DEVNULL)
            for dp, dn, fn in os.walk(H.VENDOR):
                for n in fn:
                    rel = os.path.relpath(os.path.join(dp, n), H.VENDOR)
                    self.assertEqual(H.read_bytes(os.path.join(dp, n)), H.read_bytes(os.path.join(v, rel)), rel)
            self.assertEqual(sorted(os.path.relpath(os.path.join(dp, n), v) for dp, _, fn in os.walk(v) for n in fn),
                             sorted(os.path.relpath(os.path.join(dp, n), H.VENDOR)
                                    for dp, _, fn in os.walk(H.VENDOR) for n in fn))
        finally:
            shutil.rmtree(d)

    def test_detector_equals_the_public_commit(self):
        b = _build_module()
        m = H.load(os.path.join(H.VENDOR, "MANIFEST.json"))
        for f in m["files"]:
            if f["path"].startswith("composescope/"):
                blob = subprocess.run(["git", "-C", PUBLIC, "rev-parse", "%s:%s" % (b.PUBLIC_COMMIT, f["path"])],
                                      check=True, stdout=subprocess.PIPE).stdout.decode().strip()
                self.assertEqual(blob, f["git_blob"], f["path"])


if __name__ == "__main__":
    unittest.main()
