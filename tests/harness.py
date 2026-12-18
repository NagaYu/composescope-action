"""Test harness: run the wrapper's steps as action.yml does (separate processes, -E -s -B -X utf8, from the action
directory), with a temporary workspace, RUNNER_TEMP, GITHUB_OUTPUT and GITHUB_STEP_SUMMARY. Test material only.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ACTION = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ACTION not in sys.path:   # the tests import wrapper/ in-process as well
    sys.path.insert(0, ACTION)
VENDOR = os.path.join(ACTION, "vendor")
PROBES = os.path.join(os.path.dirname(ACTION), "bench", "probes3")   # dev repository only (not in the Action)

# Fixtures. With podman-compose 1.3.0, K19 "differs" (a value-less environment entry that only .env sets);
# PLAIN has "no difference"; UNDECIDABLE "cannot decide" (include reads another file).
K19 = "services:\n  a:\n    image: busybox\n    environment:\n      - FOO\n"
K19_DOTENV = "FOO=x\n"
K19_MOVED = "# a comment that moves every line down\n" + K19
PLAIN = "services:\n  web:\n    image: nginx\n"
UNDECIDABLE = "include:\n  - other.yml\nservices:\n  web:\n    image: nginx\n"


def write(root, rel, text):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return p


def action_copy(dst, base_url, unset):
    """A copy of the Action's code under dst (wrapper/ and vendor/, as shipped), for real processes: its
    licence_config.py points at base_url (a fake server on 127.0.0.1) and, if unset, has the identifiers None. The
    shipped files are not changed (the IsoCheck Action's tests do the same). Returns dst; set Env.action to it."""
    skip = shutil.ignore_patterns("__pycache__", "*.pyc")
    for sub in ("wrapper", "vendor"):
        shutil.copytree(os.path.join(ACTION, sub), os.path.join(dst, sub), ignore=skip)
    path = os.path.join(dst, "wrapper", "licence_config.py")
    with open(path, encoding="utf-8") as fh:
        src = fh.read()
    subs = [(r"^BASE_URL = .*$", "BASE_URL = %r" % base_url)]
    if unset:
        subs += [(r"^ORGANIZATION_ID = .*$", "ORGANIZATION_ID = None"), (r"^BENEFIT_ID = .*$", "BENEFIT_ID = None")]
    for pattern, line in subs:
        src, n = re.subn(pattern, line, src, flags=re.M)
        if n != 1:
            raise AssertionError("licence_config.py: %s matched %d lines" % (pattern, n))
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(src)
    return dst


def read_outputs(path):
    out = {}
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if "<<" in line and "=" not in line.split("<<", 1)[0]:
            name, delim = line.split("<<", 1)
            j = lines.index(delim, i + 1)
            out[name] = "\n".join(lines[i + 1:j])
            i = j + 1
            continue
        if "=" in line:
            k, v = line.split("=", 1)
            out[k] = v
        i += 1
    return out


class Env(object):
    """A workspace and the runner's files. Call .step(...) for each wrapper step."""

    def __init__(self):
        self.action = ACTION   # or a copy made by action_copy()
        self.root = tempfile.mkdtemp(prefix="cs-test-")
        self.ws = os.path.join(self.root, "workspace", "proj")
        self.rt = os.path.join(self.root, "runner-temp")
        os.makedirs(self.ws)
        os.makedirs(self.rt)
        self.work = tempfile.mkdtemp(prefix="composescope.", dir=self.rt)

    def close(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def base_env(self, extra=None):
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CS_", "GITHUB_", "RUNNER_"))}
        env.update({"GITHUB_WORKSPACE": self.ws, "RUNNER_TEMP": self.rt,
                    "GITHUB_OUTPUT": os.path.join(self.root, "out-%d.txt" % len(os.listdir(self.root))),
                    "GITHUB_STEP_SUMMARY": os.path.join(self.root, "summary.md"),
                    "CS_REPOSITORY": "owner/proj"})
        env.update(extra or {})
        return env

    def step(self, *args, extra=None):
        env = self.base_env(extra)
        p = subprocess.run([sys.executable, "-E", "-s", "-B", "-X", "utf8", "-m", "wrapper"] + list(args)
                           + ["--work", self.work], cwd=self.action, env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE)
        return p.returncode, read_outputs(env["GITHUB_OUTPUT"]), p.stdout.decode("utf-8"), p.stderr.decode("utf-8")

    def licence(self, key="", extra=None):
        e = dict(extra or {})
        e["CS_LICENCE_KEY"] = key
        return self.step("licence", extra=e)

    def scan(self, tier="free", **inputs):
        extra = {"CS_" + k.upper(): v for k, v in inputs.items()}
        return self.step("scan", "--tier", tier, extra=extra)

    def write_licence(self, state, **fields):
        doc = {"schema": "composescope.licence-state/v1", "state": state, "expires_at": None,
               "key_hash_prefix": None, "expiry_notice_days": None, "unverified_cause": None}
        doc.update(fields)
        with open(os.path.join(self.work, "licence.json"), "w", encoding="utf-8") as fh:
            json.dump(doc, fh)

    def summary(self):
        p = os.path.join(self.root, "summary.md")
        if not os.path.exists(p):
            return ""
        with open(p, encoding="utf-8") as fh:
            return fh.read()

    def out_dir(self):
        return os.path.join(self.rt, "composescope-out")


def reference(tree, rel, *opts):
    """The public CLI's bytes (python3 -m composescope check <rel> --format json ...) run at the tree root."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CS_", "PYTHON"))}
    env["PYTHONPATH"] = VENDOR
    p = subprocess.run([sys.executable, "-B", "-m", "composescope", "check", rel, "--format", "json"] + list(opts),
                       cwd=tree, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return p.returncode, p.stdout


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()
