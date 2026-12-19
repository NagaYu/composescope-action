"""Rebuild vendor/ from the public ComposeScope repository's commit. Never run by the Action.

    python3 tools/build_vendor.py --public <clone of NagaYu/composescope> --yaml-from <dir with the 18 PyYAML files>

What it writes (and nothing else under vendor/):

  vendor/composescope/      the detector, byte for byte from the public commit PUBLIC_COMMIT (`git show`), the tree
                            `composescope/` of which must be PUBLIC_TREE (ComposeScope 0.5.0);
  vendor/LICENSE            a record copy of the public repository's LICENSE at that commit (evaluation only; inside
                            the Action the detector runs under EULA.md and LICENSE-PAID-TERMS.md, not under it);
  vendor/yaml/              PyYAML 6.0.3, the 17 pure-Python modules and its LICENSE, byte for byte as bundled in the
                            IsoCheck Action (NagaYu/isocheck-action 7818bc3, vendor/yaml/, checked against that
                            Action's MANIFEST: YAML_SHA256 below). No C extension: ComposeScope loads YAML with
                            yaml.SafeLoader explicitly, never CSafeLoader;
  vendor/MANIFEST.json      composescope.vendor-manifest/v1: path, bytes, sha256, git blob and source of every file.

The build is deterministic: the same inputs give the same bytes (tests/test_vendor.py rebuilds and compares).
"""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys

PUBLIC_REPO = "NagaYu/composescope"
PUBLIC_COMMIT = "31d41ae08c4425bd0c5c8ebea1acfb2e25a39e6f"   # "ComposeScope 0.5.0: fixes from an adversarial fuzz audit"
PUBLIC_TREE = "4218fcc6796e90cfd19155035e0d74198ee9b7f1"     # composescope/ at PUBLIC_COMMIT
DETECTOR_VERSION = "0.5.0"
YAML_SOURCE = "NagaYu/isocheck-action@7818bc348cb11af2d60e3cb6e1499b5cba48a928:vendor/yaml"
YAML_SHA256 = {   # copied from NagaYu/isocheck-action vendor/MANIFEST.json at 7818bc3 (PyYAML 6.0.3, pure Python)
    "LICENSE": "8d3928f9dc4490fd635707cb88eb26bd764102a7282954307d3e5167a577e8a4",
    "__init__.py": "b19dfcc333d6a75dfd73073901164507252f271b41d3b5f7d85510033a0547a7",
    "composer.py": "fcaa37d16afa783594794a5ab94193dcb720f503c19ce3d59539c8311189f453",
    "constructor.py": "90d8247da78b524c10618fd0e857f54f3d97570fe91b5c5513d024ef3faf88b0",
    "cyaml.py": "e99ac01bd7c062f7557b614aff0d21997a06ed962ca185306a91bc0a20bbd87d",
    "dumper.py": "3cb72d66563064ba7b5e679477046ebf89d8399d940670c8532f3e94a7cb17ea",
    "emitter.py": "8e086d694ede170837d5b1b407b45979aff6f40762f422a65eafd08e04290a44",
    "error.py": "021f73fada072546c4f63f8cf18a7181244ce4280b09cc15cc980b2d1176171a",
    "events.py": "e74fd392c810884e2ea7e94aa3f57e9c1cbeb402319083d0c58e6a0e1282787c",
    "loader.py": "5156becc8aa6905482218abf3e04869b835226db4763645fff3438fdbd5f1cdd",
    "nodes.py": "80f28d8fca4a09d87677882bde021820d9cf39a3b11a12405226211919cf13ce",
    "parser.py": "8a55a9e6fbe0a07146cef3990c8b45a068c3e83e369e1959ad9ca30306b4a09a",
    "reader.py": "d1d9b38ab3a20c6e17a38d519ee412ecaf6b918df18c78956ac7c330d4ea08dc",
    "representer.py": "22e58ff9c016f6c1ca1274b4802a926bcf78935060e1c813c5a0f021c6d143e6",
    "resolver.py": "f4bf9561f9b89961f1503d558385fbae30d12bfed565de9bf76c33abb63620a6",
    "scanner.py": "60433788b652690c17710460da5d91e0c753d3318fd85f5e1e42862a71f25906",
    "serializer.py": "0a1b85826854d35863e31808f0668abfabdf33606e8f06bd8bb7761401e3edc0",
    "tokens.py": "953408cd2570f0c83dc2fe39f7e4e388e41eeb05738aa69196a5f6ffcf6ba79e",
}
SCHEMA = "composescope.vendor-manifest/v1"
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def blob_sha1(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def git(repo, *args):
    return subprocess.run(["git", "-C", repo] + list(args), check=True, stdout=subprocess.PIPE).stdout


def entry(rel, data, source):
    return {"path": rel, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "git_blob": blob_sha1(data), "source": source}


def build(public, yaml_from, vendor):
    tree = git(public, "rev-parse", PUBLIC_COMMIT + ":composescope").decode().strip()
    if tree != PUBLIC_TREE:
        raise SystemExit("composescope/ at %s is %s, expected %s" % (PUBLIC_COMMIT, tree, PUBLIC_TREE))
    names = git(public, "ls-tree", "-r", "--name-only", PUBLIC_COMMIT, "composescope").decode().split("\n")
    names = sorted(n for n in names if n)
    files = {}
    for n in names:
        files[n] = (git(public, "show", "%s:%s" % (PUBLIC_COMMIT, n)), "%s@%s:%s" % (PUBLIC_REPO, PUBLIC_COMMIT, n))
    files["LICENSE"] = (git(public, "show", PUBLIC_COMMIT + ":LICENSE"),
                        "%s@%s:LICENSE" % (PUBLIC_REPO, PUBLIC_COMMIT))
    ynames = sorted(os.listdir(yaml_from))
    if len(ynames) != 18 or "LICENSE" not in ynames or any(
            n != "LICENSE" and not n.endswith(".py") for n in ynames):
        raise SystemExit("expected PyYAML's 17 .py files and LICENSE in %s, got %s" % (yaml_from, ynames))
    for n in ynames:
        with open(os.path.join(yaml_from, n), "rb") as fh:
            data = fh.read()
        want = YAML_SHA256.get(n)
        if hashlib.sha256(data).hexdigest() != want:
            raise SystemExit("yaml/%s does not match the IsoCheck bundle" % n)
        files["yaml/" + n] = (data, "%s/%s" % (YAML_SOURCE, n))
    for sub in ("composescope", "yaml"):
        shutil.rmtree(os.path.join(vendor, sub), ignore_errors=True)
    for rel, (data, _src) in files.items():
        full = os.path.join(vendor, *rel.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(data)
    manifest = {
        "schema": SCHEMA,
        "detector": {"name": "composescope", "version": DETECTOR_VERSION},
        "public_release": {"repo": PUBLIC_REPO, "commit": PUBLIC_COMMIT, "composescope_tree": PUBLIC_TREE,
                           "tag": None, "note": "the public repository has no tags; the commit is its main at 0.5.0"},
        "files": [entry(rel, files[rel][0], files[rel][1]) for rel in sorted(files)],
    }
    with open(os.path.join(vendor, "MANIFEST.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return manifest


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--public", required=True, help="a git clone of NagaYu/composescope holding PUBLIC_COMMIT")
    ap.add_argument("--yaml-from", required=True, help="the IsoCheck Action's vendor/yaml directory")
    ap.add_argument("--vendor", default=os.path.join(HERE, "vendor"))
    a = ap.parse_args(argv)
    m = build(a.public, a.yaml_from, a.vendor)
    sys.stdout.write("vendor: %d files\n" % len(m["files"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
