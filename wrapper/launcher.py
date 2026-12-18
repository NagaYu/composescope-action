"""Run the bundled ComposeScope CLI on one Compose file, in its own process.

The process is started as

    <python> -E -s -B -X utf8 -c <LAUNCHER> <vendor dir> check --format json --podman <P>
             [--env K=V ...] [--profile NAME ...] [--no-dotenv] -- <file>

with the input tree's root as the working directory, and <file> the tree-relative path (with "/" separators). The
CLI reads the file and the `.env` beside it, and takes the project directory name from the file's directory, so the
report is the bytes `python3 -m composescope check <file> --format json --podman <P> ...` prints when run at the
tree root (reference_command; tests/test_scan.py compares them).

LAUNCHER (the IsoCheck Action's launcher, adapted: the module imported) first replaces sys.path[0] -- with `-c` it
is '' (the working directory, i.e. the untrusted input tree) -- by the vendor directory's absolute path, removes that
argument, sets stdout's newline to LF, and only then imports `composescope.cli`. Before the replacement it imports
nothing but `sys`. A `yaml.py`, `composescope/` or stdlib-named module placed in the input tree is therefore never
imported (the tests plant such files). -X utf8: stdout is UTF-8 on every runner (Windows included); -E: PYTHON*
variables are ignored; -B: no .pyc is written. Environment variables of this Action (CS_*) are removed from the
child's environment; the CLI never reads the environment anyway (`--env` declares variables).

`--` ends the options so that a file name starting with '-' is a file.
"""
import json
import os
import subprocess
import sys

LAUNCHER = ("import sys; v = sys.argv.pop(1); sys.path[0] = v; sys.stdout.reconfigure(newline=chr(10)); "
            "from composescope.cli import main; sys.exit(main(sys.argv[1:]))")

# The CLI's exit status (README "What it answers"): 0 no difference, 1 differs, 2 cannot decide, 64 usage error.
VERDICT_EXIT = {"no_diff": 0, "diff": 1, "undecidable": 2}
EXIT_USAGE = 64


def child_env(environ):
    return {k: v for k, v in environ.items() if not k.startswith("CS_")}


def cli_options(podman, env_pairs=(), profiles=(), no_dotenv=False):
    """The options after `check`, in a fixed order."""
    args = ["--format", "json", "--podman", podman]
    for k, v in env_pairs:
        args += ["--env", "%s=%s" % (k, v)]
    for p in profiles:
        args += ["--profile", p]
    if no_dotenv:
        args.append("--no-dotenv")
    return args


def command(python, vendor_dir, rel_file, podman, env_pairs=(), profiles=(), no_dotenv=False):
    return ([python, "-E", "-s", "-B", "-X", "utf8", "-c", LAUNCHER, os.path.abspath(vendor_dir), "check"]
            + cli_options(podman, env_pairs, profiles, no_dotenv) + ["--", rel_file])


def reference_command(python, rel_file, podman, env_pairs=(), profiles=(), no_dotenv=False):
    """The public command line (run at the tree root with PYTHONPATH=<vendor dir>). Not used by the Action."""
    return [python, "-m", "composescope", "check", rel_file] + cli_options(podman, env_pairs, profiles, no_dotenv)


def run(vendor_dir, tree, rel_file, podman, env_pairs=(), profiles=(), no_dotenv=False, python=None, environ=None):
    """Run the CLI for one file. Returns a dict:

      kind     "verdict"      exit 0, 1 or 2 with a report on stdout whose verdict gives that exit status
               "input-error"  exit 64 and nothing on stdout (the file could not be read, or a bad --env value)
               "internal"     anything else (could not start, crashed, no report, exit status and verdict disagree)
      code     the process exit status (None when it could not start)
      stdout   the bytes printed (the report, byte for byte, for kind "verdict")
      report   the parsed report (kind "verdict")
      message  one line for the log and the summary
    """
    cmd = command(python or sys.executable, vendor_dir, rel_file, podman, env_pairs, profiles, no_dotenv)
    try:
        p = subprocess.run(cmd, cwd=tree, env=child_env(environ if environ is not None else os.environ),
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as e:
        return {"kind": "internal", "code": None, "stdout": b"", "report": None,
                "message": "the detector could not be started (%s)" % type(e).__name__}
    err = p.stderr.decode("utf-8", "replace").strip().splitlines()
    last = next((l for l in err if l.startswith("composescope:")), err[-1] if err else "")[:300]
    res = {"kind": "internal", "code": p.returncode, "stdout": p.stdout, "report": None, "message": last}
    if p.returncode == EXIT_USAGE and not p.stdout:
        res["kind"] = "input-error"
        return res
    if p.returncode in (0, 1, 2) and p.stdout:
        try:
            doc = json.loads(p.stdout.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            doc = None
        if (isinstance(doc, dict) and isinstance(doc.get("tool"), dict) and doc["tool"].get("name") == "composescope"
                and VERDICT_EXIT.get(doc.get("verdict")) == p.returncode
                and isinstance(doc.get("findings"), list) and isinstance(doc.get("classes"), dict)):
            res["kind"] = "verdict"
            res["report"] = doc
            res["message"] = ""
            return res
        res["message"] = "the detector exited with %d without a report%s" % (p.returncode,
                                                                           (": " + last) if last else "")
        return res
    res["message"] = "the detector exited with %d%s" % (p.returncode, (": " + last) if last else "")
    return res
