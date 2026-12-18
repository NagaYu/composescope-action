"""Entry point of the wrapper (the Action's own code; the detector is never imported here).

    <python> -E -s -B -X utf8 -m wrapper licence-prep --work DIR
    <python> -E -s -B -X utf8 -m wrapper licence      --work DIR
    <python> -E -s -B -X utf8 -m wrapper scan         --work DIR --tier free|paid
    <python> -E -s -B -X utf8 -m wrapper cleanup      --work DIR

run from the action directory (action.yml), in that order. DIR is the run's work directory (made by action.yml's
`init` step under RUNNER_TEMP).

licence (the IsoCheck Action's licence steps, adapted: the environment variable names and the product name): one
verification per run, whatever the mode. `licence-prep` gives the cache key (a hash) for actions/cache; `licence`
writes DIR/licence.json and the step outputs `tier` (free | paid) and `cache-save`. The licence key (CS_LICENCE_KEY)
is in the environment of these two steps only, and the network modules are imported inside them only. A pull request
from a fork is free (GitHub passes it no secrets; the key is treated as empty). While this build's Polar identifiers
are unset (wrapper/licence_config.py) every run is FREE_UNCONFIGURED whatever the key, and nothing is sent.

scan: `--tier` is the licence step's output, checked against DIR/licence.json; when they disagree, or licence.json is
missing or unreadable, the run is free.
  * `mode: scan`, both tiers: the tree's Compose files (wrapper/selection.py), one CLI process per file
    (wrapper/launcher.py); reports/<n>.json are the CLI's bytes; the exit code is wrapper/scan.py's. Paid adds
    SARIF and JUnit.
  * `mode: diff` / `org` in the free tier: a report-only scan of the head tree (diff: `head-path`, else `path`) / of
    the working tree (org): findings and *cannot decide* do not fail (exit 0); input errors still give 2.
  * paid `mode: diff`: base and head scanned with the same options, compared by wrapper/diff.py; writes
    composescope-diff.json, and the head's SARIF (with baselineState) and JUnit. Exit: the diff gate (0 / 1), 2 for
    an input error of the Action or of a head file (with `on-input-error: fail`).
  * paid `mode: org`: the listed checkouts (wrapper/org.py), each scanned as in `mode: scan`; writes
    composescope-org.json. Exit: `fail-on: none` (default) 0; `fail-on: differs` the scan rule over every file.
  * `on-licence-loss: fail` and the licence was lost (FREE_INVALID, FREE_EXPIRED): at least exit 1, in any mode.

Files written under out-dir: reports/<n>.json (the head's, in diff), reports/base/<n>.json (paid diff),
reports/org/<i>/<n>.json (paid org), reports/index.json (which file each report is), composescope.sarif and junit.xml
(paid), composescope-diff.json / composescope-org.json (paid). Those names left by an earlier run are removed first;
nothing else in out-dir is touched.
"""
import argparse
import json
import os
import re
import shutil
import sys
import traceback

from . import diff, gh, junit, licence_state, org, render, sarif, scan, selection, vendor_check

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENDOR = os.path.join(HERE, "vendor")
LICENCE = licence_state.FILENAME
ERRORS = "errors.json"
KEY_ENV = "CS_LICENCE_KEY"
LICENCE_CACHE_DIRNAME = "composescope-licence-cache"   # = licence.CACHE_DIRNAME (tested)
WORK_PREFIX = "composescope."
LOST_STATES = ("FREE_INVALID", "FREE_EXPIRED")
TIERS = ("free", "paid")
REPORTS_DIR = "reports"
INDEX_NAME = "index.json"
INDEX_SCHEMA = "composescope.action-index/v1"
OUT_DIR_DEFAULT = "composescope-out"
PODMAN = ("1.6.0", "1.5.0", "1.3.0")
_REPORT_NAME = re.compile(r"^[0-9]+\.json$")
_DIGITS = re.compile(r"^[0-9]+$")
_ENV_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

CHOICES = {
    "mode": ("scan", "diff", "org"),
    "podman": PODMAN,
    "no_dotenv": ("false", "true"),
    "cannot_decide": ("warn", "fail"),
    "on_input_error": ("fail", "warn"),
    "on_error": ("warn", "fail"),
    "on_licence_loss": ("free", "fail"),
}
DEFAULTS = {"mode": "scan", "podman": "1.6.0", "no_dotenv": "false", "cannot_decide": "warn",
            "on_input_error": "fail", "on_error": "warn", "on_licence_loss": "free"}
ENV = {"mode": "CS_MODE", "podman": "CS_PODMAN", "no_dotenv": "CS_NO_DOTENV", "cannot_decide": "CS_CANNOT_DECIDE",
       "on_input_error": "CS_ON_INPUT_ERROR", "on_error": "CS_ON_ERROR", "on_licence_loss": "CS_ON_LICENCE_LOSS",
       "path": "CS_PATH", "files": "CS_FILES", "env": "CS_ENV", "profiles": "CS_PROFILES", "out_dir": "CS_OUT_DIR",
       "base_path": "CS_BASE_PATH", "head_path": "CS_HEAD_PATH", "fail_on": "CS_FAIL_ON",
       "fail_on_cannot_decide": "CS_FAIL_ON_CANNOT_DECIDE", "repos": "CS_REPOS", "repos_file": "CS_REPOS_FILE",
       "max_repos": "CS_MAX_REPOS"}


# ---------------------------------------------------------------------------------------------- inputs
def read_inputs(env):
    """(opts, problems). Values are matched exactly."""
    raw = {k: (env.get(v) or "") for k, v in ENV.items()}
    opts, problems = {}, []
    for k, choices in CHOICES.items():
        val = raw[k].strip() or DEFAULTS[k]
        if val not in choices:
            problems.append("%s: %r is not one of %s" % (k.replace("_", "-"), val, ", ".join(choices)))
            val = DEFAULTS[k]
        opts[k] = val
    opts["no_dotenv"] = opts["no_dotenv"] == "true"
    pairs = []
    for n, line in enumerate(raw["env"].splitlines(), 1):
        s = line.strip()
        if not s:
            continue
        k, eq, v = s.partition("=")
        if not eq or not _ENV_KEY.match(k):
            problems.append("env line %d: expected KEY=VALUE with KEY a variable name" % n)
            continue
        pairs.append((k, v))
    opts["env_pairs"] = pairs
    opts["profiles"] = [p for p in raw["profiles"].split() if p]
    for k in ("path", "files", "out_dir", "base_path", "head_path", "fail_on", "fail_on_cannot_decide", "repos",
              "repos_file", "max_repos"):
        opts[k] = raw[k].strip() if k != "files" else raw[k]
    return opts, problems


def _under(ws, raw):
    if not raw:
        return ws
    return os.path.normpath(raw if os.path.isabs(raw) else os.path.join(ws, raw))


def _inside(ws, p):
    try:
        return os.path.commonpath([os.path.realpath(ws), os.path.realpath(p)]) == os.path.realpath(ws)
    except ValueError:
        return False


def _rel(ws, p):
    rel = os.path.relpath(os.path.realpath(p), os.path.realpath(ws)).replace(os.sep, "/")
    return "" if rel == "." else rel


def fork_head(env):
    head = (env.get("CS_PR_HEAD_REPO") or "").strip()
    if head and head != (env.get("CS_REPOSITORY") or "").strip():
        return head
    return None


# ---------------------------------------------------------------------------------------------- out-dir
def _remove_file(p):
    if os.path.isfile(p) and not os.path.islink(p):
        os.remove(p)


def _clear_reports(d):
    if os.path.isdir(d) and not os.path.islink(d):
        for name in os.listdir(d):
            if _REPORT_NAME.match(name) or name == INDEX_NAME:
                _remove_file(os.path.join(d, name))


def prepare_out(out_dir):
    rd = os.path.join(out_dir, REPORTS_DIR)
    os.makedirs(rd, exist_ok=True)
    _clear_reports(rd)
    _clear_reports(os.path.join(rd, "base"))
    od = os.path.join(rd, "org")
    if os.path.isdir(od) and not os.path.islink(od):
        for n in os.listdir(od):
            sub = os.path.join(od, n)
            if _DIGITS.match(n) and os.path.isdir(sub) and not os.path.islink(sub):
                _clear_reports(sub)
                if not os.listdir(sub):
                    os.rmdir(sub)
    for name in (sarif.FILE_NAME, junit.FILE_NAME, diff.FILE_NAME, org.FILE_NAME):
        _remove_file(os.path.join(out_dir, name))
    return rd


def _write_bytes(p, data):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
    os.replace(tmp, p)
    return os.path.abspath(p)


def write_reports(rd, results, tree_rel):
    """reports/<n>.json (the CLI's bytes) and reports/index.json. Returns the report paths, in order."""
    paths, index = [], []
    for n, r in enumerate(results, 1):
        entry = {"n": n, "path": render.ws_path(tree_rel, r["path"]), "result": render.state_of(r), "report": None}
        if r["kind"] == "verdict":
            p = _write_bytes(os.path.join(rd, "%d.json" % n), r["stdout"])
            paths.append(p)
            entry["report"] = "%d.json" % n
        else:
            entry["message"] = r.get("message") or ""
        index.append(entry)
    _write_bytes(os.path.join(rd, INDEX_NAME),
                 (json.dumps({"schema": INDEX_SCHEMA, "files": index}, sort_keys=True, ensure_ascii=False, indent=1)
                  + "\n").encode("utf-8"))
    return paths


# ---------------------------------------------------------------------------------------------- scan step
def run_scan(env, tier="free", lic=None, licence_notes=(), python=None):
    """Returns the exit code. Writes the outputs, the summary and the annotations."""
    python = python or sys.executable
    ws = os.path.abspath(env.get("GITHUB_WORKSPACE") or os.getcwd())
    opts, problems = read_inputs(env)
    mode = opts["mode"]
    paid = tier == "paid"
    lost = (not paid) and lic is not None and lic["state"] in LOST_STATES
    notes = list(licence_notes)
    outputs = {"licence-state": lic["state"] if lic else "", "exit-code": "", "report-paths": "",
               "differs-count": "", "undecidable-count": "", "finding-count": "", "sarif-path": "",
               "junit-path": "", "diff-path": "", "org-path": "", "new-difference-count": "", "gate": ""}
    report_only = mode != "scan" and not paid
    if report_only:
        notes.append("mode: %s needs a licence; this free run is a report-only scan of the %s tree "
                     "(differences and cannot-decide do not fail the step)" % (mode, "head" if mode == "diff" else
                                                                               "working"))

    def finish(code, summary_body, annotate_cb=None):
        if lost and opts["on_licence_loss"] == "fail":
            code = scan.heaviest([code, 1])
        for p in problems:
            gh.error("invalid input: %s" % p, title=render.TITLE)
        if annotate_cb:
            annotate_cb()
        for k, v in outputs.items():
            gh.set_output(k, v)
        gh.append_summary(render.band(tier, lic, notes) + summary_body)
        return code

    problems.extend(vendor_check.check(VENDOR))
    if problems:
        outputs["exit-code"] = "2"
        return finish(2, "Nothing was checked: %d problem(s) with the inputs or the bundle (see the annotations).\n"
                      % len(problems))

    out_dir = _under(ws, opts["out_dir"]) if opts["out_dir"] else os.path.join(
        env.get("RUNNER_TEMP") or ws, OUT_DIR_DEFAULT)
    rd = prepare_out(out_dir)

    def scan_one(tree_raw, label):
        tree = _under(ws, tree_raw)
        if not os.path.isdir(tree) or not _inside(ws, tree):
            raise selection.InputError("%s: %r is not a directory inside the workspace" % (label, tree_raw or "."))
        return tree, _rel(ws, tree), scan.scan_tree(VENDOR, tree, opts["files"], opts, python, env)

    try:
        if mode == "diff" and paid:
            return _run_diff(ws, opts, rd, out_dir, scan_one, outputs, finish)
        if mode == "org" and paid:
            return _run_org(ws, opts, rd, out_dir, python, env, outputs, finish)
        tree_raw = (opts["head_path"] or opts["path"]) if mode == "diff" else opts["path"]
        tree, tree_rel, res = scan_one(tree_raw, "head-path" if (mode == "diff" and opts["head_path"]) else "path")
    except (selection.InputError, org.InputError) as e:
        problems.append(str(e))
        outputs["exit-code"] = "2"
        return finish(2, "Nothing was checked (invalid input).\n")
    results = res["files"]
    outputs["report-paths"] = "\n".join(write_reports(rd, results, tree_rel))
    codes = [scan.file_code(r, opts) for r in results]
    if report_only:
        codes = [c if c == 2 else 0 for c in codes]
    code = scan.heaviest(codes)
    c = scan.counts(results)
    outputs.update({"exit-code": str(code), "differs-count": str(c["differs"]),
                    "undecidable-count": str(c["undecidable"]), "finding-count": str(c["findings"])})
    if paid:
        items = [(render.ws_path(tree_rel, r["path"]), r) for r in results]
        outputs["sarif-path"] = _write_bytes(os.path.join(out_dir, sarif.FILE_NAME),
                                             sarif.render(sarif.build(items, _tool_version(results))).encode())
        outputs["junit-path"] = _write_bytes(os.path.join(out_dir, junit.FILE_NAME), junit.build(items).encode())
    return finish(code, render.scan_summary(results, tree_rel, res["over_limit"]),
                  lambda: render.annotate(results, tree_rel, gating=not report_only))


def _tool_version(results):
    for r in results:
        if r["kind"] == "verdict":
            return (r["report"].get("tool") or {}).get("version") or ""
    return ""


def _run_diff(ws, opts, rd, out_dir, scan_one, outputs, finish):
    fail_on = opts["fail_on"] or "new-difference"
    fcd = opts["fail_on_cannot_decide"] or "false"
    if fail_on not in diff.FAIL_ON:
        raise selection.InputError("fail-on: %r is not one of %s (mode: diff)" % (fail_on, ", ".join(diff.FAIL_ON)))
    if fcd not in ("false", "true"):
        raise selection.InputError("fail-on-cannot-decide: %r is not one of false, true" % fcd)
    if not opts["base_path"]:
        raise selection.InputError("base-path: required for mode: diff")
    head_raw = opts["head_path"] or opts["path"]
    bt, ht = _under(ws, opts["base_path"]), _under(ws, head_raw)
    if os.path.realpath(bt) == os.path.realpath(ht) or _inside(bt, ht) or _inside(ht, bt):
        raise selection.InputError("base-path and head-path must be two sibling checkouts, neither inside the other")
    _bt, base_rel, base = scan_one(opts["base_path"], "base-path")
    _ht, head_rel, head = scan_one(head_raw, "head-path")
    outputs["report-paths"] = "\n".join(write_reports(rd, head["files"], head_rel))
    write_reports(os.path.join(rd, "base"), base["files"], base_rel)
    entries = diff.compare(base["files"], head["files"])
    g = diff.gate(entries, fail_on, fcd == "true")
    doc = diff.document(entries, base_rel, head_rel, opts["podman"], fail_on, fcd == "true", g,
                        base["over_limit"], head["over_limit"])
    outputs["diff-path"] = _write_bytes(os.path.join(out_dir, diff.FILE_NAME), diff.render_json(doc).encode())
    new_keys = {}
    for e in entries:
        ks = {}
        for f in e["new"]:
            k = diff.finding_key(f)
            ks[k] = ks.get(k, 0) + 1
        new_keys[render.ws_path(head_rel, e["path"])] = ks
    items = [(render.ws_path(head_rel, r["path"]), r) for r in head["files"]]
    outputs["sarif-path"] = _write_bytes(os.path.join(out_dir, sarif.FILE_NAME),
                                         sarif.render(sarif.build(items, _tool_version(head["files"]),
                                                                  new_keys)).encode())
    outputs["junit-path"] = _write_bytes(os.path.join(out_dir, junit.FILE_NAME), junit.build(items).encode())
    head_input = [r for r in head["files"] if r["kind"] == "input-error"]
    code = 1 if g == "fail" else 0
    if head_input and opts["on_input_error"] == "fail":
        code = scan.heaviest([code, 2])
    if any(r["kind"] == "internal" for r in head["files"]) and opts["on_error"] == "fail":
        code = scan.heaviest([code, 2])
    c = scan.counts(head["files"])
    outputs.update({"exit-code": str(code), "differs-count": str(c["differs"]),
                    "undecidable-count": str(c["undecidable"]), "finding-count": str(c["findings"]),
                    "new-difference-count": str(doc["new_difference_count"]), "gate": g})

    def annotate():
        for e in entries:
            path = render.ws_path(head_rel, e["path"])
            for f in e["new"]:
                msg = "new difference: " + "; ".join("%s: %s" % kv for kv in sorted((f.get("engines") or {}).items()))
                (gh.error if fail_on != "none" else gh.warning)(msg, file=path, line=str(f.get("line") or 1),
                                                                title="%s %s" % (render.TITLE, f.get("rule") or ""))
            if e["became_undecidable"]:
                gh.warning("this file can no longer be decided", file=path, title=render.TITLE)
        for r in base["files"]:
            if r["kind"] != "verdict":
                gh.warning("base file %s: %s (not counted: the base tree)" % (r["path"], r.get("message") or ""),
                           title=render.TITLE)
        for r in head["files"]:
            if r["kind"] != "verdict":
                gh.warning("%s: %s" % (r["kind"], r.get("message") or ""), file=render.ws_path(head_rel, r["path"]),
                           title=render.TITLE)

    body = ["### Pull-request diff: gate **%s** (fail-on: %s)\n" % (g, fail_on),
            "\nNew differences: %d. Resolved: %d. Files that can no longer be decided: %d.\n"
            % (doc["new_difference_count"], doc["resolved_count"], doc["became_undecidable_count"])]
    rows = ["| File | Status | Base | Head | New | Resolved |", "|---|---|---|---|---|---|"]
    for e in entries:
        rows.append("| %s | %s | %s | %s | %d | %d |" % (gh.md(render.ws_path(head_rel, e["path"])), e["status"],
                                                        render.LABEL.get(e["verdict"]["base"], "—"),
                                                        render.LABEL.get(e["verdict"]["head"], "—"),
                                                        len(e["new"]), len(e["resolved"])))
    body.append("\n" + "\n".join(rows) + "\n")
    shown = 0
    for e in entries:
        for f in e["new"]:
            if shown >= render.MAX_DETAIL:
                break
            shown += 1
            body.append("- new in %s, line %s **%s**: %s\n" % (
                gh.md(render.ws_path(head_rel, e["path"])), f.get("line"), gh.md(f.get("rule") or ""),
                gh.md("; ".join("%s: %s" % kv for kv in sorted((f.get("engines") or {}).items())))))
    body.append(render.scan_summary(head["files"], head_rel, head["over_limit"], heading="Head tree"))
    return finish(code, "".join(body), annotate)


def _run_org(ws, opts, rd, out_dir, python, env, outputs, finish):
    fail_on = opts["fail_on"] or "none"
    if fail_on not in org.FAIL_ON:
        raise org.InputError("fail-on: %r is not one of %s (mode: org)" % (fail_on, ", ".join(org.FAIL_ON)))
    try:
        max_repos = int(opts["max_repos"] or "100")
        if max_repos < 1:
            raise ValueError
    except ValueError:
        raise org.InputError("max-repos: %r is not a whole number of 1 or more" % opts["max_repos"])
    rf_text = ""
    if opts["repos_file"]:
        rf = _under(ws, opts["repos_file"])
        if not _inside(ws, rf) or not os.path.isfile(rf):
            raise org.InputError("repos-file: %r is not a file inside the workspace" % opts["repos_file"])
        with open(rf, encoding="utf-8", errors="replace") as fh:
            rf_text = fh.read()
    entries = org.read_list(opts["repos"], rf_text)
    if not entries:
        raise org.InputError("repos / repos-file: list at least one checked-out repository for mode: org")
    ok, skipped = org.resolve(ws, entries)
    for rel, _full in ok[max_repos:]:
        skipped.append({"path": rel, "reason": "over-max-repos"})
    ok = ok[:max_repos]
    repos, all_codes, all_items, all_results = [], [], [], []
    for i, (rel, full) in enumerate(ok, 1):
        res = scan.scan_tree(VENDOR, full, opts["files"], opts, python, env)
        if not res["files"]:
            skipped.append({"path": rel, "reason": "no-file"})
            continue
        sub = os.path.join(rd, "org", str(i))
        os.makedirs(sub, exist_ok=True)
        write_reports(sub, res["files"], rel)
        all_codes += [scan.file_code(r, opts) for r in res["files"]]
        all_items += [(render.ws_path(rel, r["path"]), r) for r in res["files"]]
        all_results += res["files"]
        c = scan.counts(res["files"])
        repos.append({"n": i, "path": rel, "counts": c, "over_limit": res["over_limit"],
                      "files": [{"path": r["path"], "result": render.state_of(r),
                                 "findings": len(r["report"].get("findings") or []) if r["kind"] == "verdict" else 0,
                                 "report": "org/%d/%d.json" % (i, n) if r["kind"] == "verdict" else None}
                                for n, r in enumerate(res["files"], 1)]})
    scan_code = scan.heaviest(all_codes)
    g = "fail" if (fail_on == "differs" and scan_code != 0) else "pass"
    code = scan_code if fail_on == "differs" else 0
    doc = org.document(repos, skipped, opts["podman"], fail_on, g)
    outputs["org-path"] = _write_bytes(os.path.join(out_dir, org.FILE_NAME), org.render_json(doc).encode())
    outputs["sarif-path"] = _write_bytes(os.path.join(out_dir, sarif.FILE_NAME),
                                         sarif.render(sarif.build(all_items, _tool_version(all_results))).encode())
    outputs["junit-path"] = _write_bytes(os.path.join(out_dir, junit.FILE_NAME), junit.build(all_items).encode())
    c = scan.counts(all_results)
    outputs.update({"exit-code": str(code), "differs-count": str(c["differs"]),
                    "undecidable-count": str(c["undecidable"]), "finding-count": str(c["findings"]), "gate": g})
    rows = ["| Repository | Files | Differs | Cannot decide | Differences |", "|---|---|---|---|---|"]
    for r in repos:
        rows.append("| %s | %d | %d | %d | %d |" % (gh.md(r["path"]), r["counts"]["files"], r["counts"]["differs"],
                                                    r["counts"]["undecidable"], r["counts"]["findings"]))
    body = "### Organisation scan: %d repositor%s, gate **%s** (fail-on: %s)\n\n%s\n" % (
        len(repos), "y" if len(repos) == 1 else "ies", g, fail_on, "\n".join(rows))
    if skipped:
        body += "\nNot scanned: " + ", ".join("%s (%s)" % (gh.md(s["path"]), s["reason"]) for s in skipped) + "\n"
    return finish(code, body)


# ---------------------------------------------------------------------------------------------- work directory
def _write_json(work, name, doc):
    p = os.path.join(work, name)
    tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(doc, fh, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, p)


def _read_json(work, name):
    with open(os.path.join(work, name), encoding="utf-8") as fh:
        return json.load(fh)


def record_error(work, step, message):
    """DIR/errors.json: [{"step", "message"}]. The message is ours (an exception's type at most, never its text)."""
    try:
        errs = _read_json(work, ERRORS)
        if not isinstance(errs, list):
            errs = []
    except (OSError, ValueError):
        errs = []
    errs.append({"step": step, "message": message})
    try:
        _write_json(work, ERRORS, errs)
    except OSError:
        pass


def read_errors(work):
    try:
        errs = _read_json(work, ERRORS)
    except (OSError, ValueError):
        return []
    return [e for e in errs if isinstance(e, dict) and isinstance(e.get("step"), str)
            and isinstance(e.get("message"), str)] if isinstance(errs, list) else []


# ---------------------------------------------------------------------------------------------- licence
def _key(env):
    return "" if fork_head(env) else env.get(KEY_ENV, "")


def cmd_licence_prep(work, env):
    outs = {"cache-key": "", "cache-restore-prefix": "", "cache-path": ""}
    try:
        from . import licence, licence_config   # the licence steps only
        rt = env.get("RUNNER_TEMP") or ""
        if rt and os.path.isabs(rt):
            ref = licence_config.provider_ref()
            outs = licence.prepare(_key(env), rt, licence.SystemClock(), licence_config.PROVIDER,
                                   ref.get("organization_id"), ref.get("benefit_id"))
    except Exception as e:
        record_error(work, "licence-prep", "the cache key could not be prepared (%s)" % type(e).__name__)
        outs = {"cache-key": "", "cache-restore-prefix": "", "cache-path": ""}
    for k in ("cache-key", "cache-restore-prefix", "cache-path"):
        gh.set_output(k, outs[k])


def cmd_licence(work, env):
    from . import licence, licence_config   # the licence steps only
    ref = licence_config.provider_ref()
    configured = licence.identifiers_set(ref.get("organization_id"), ref.get("benefit_id"))
    doc = licence_state.free_no_key() if configured else licence_state.free_unconfigured()
    save = False
    try:
        _write_json(work, LICENCE, doc)
        new, save = licence.run(_key(env), env.get("CS_CACHE_PATH", ""), env.get("CS_CACHE_HIT", ""),
                                licence_config.adapter(), ref)
        doc = licence_state.validate(new)
        _write_json(work, LICENCE, doc)
    except Exception as e:
        save = False
        record_error(work, "licence", "the licence step failed (%s)" % type(e).__name__)
        if configured and licence.normalise_key(_key(env)):   # fail-open for a configured build
            doc = licence_state.make("PAID_UNVERIFIED", unverified_cause="action_side")
        try:
            _write_json(work, LICENCE, doc)
        except OSError:
            pass
    gh.set_output("tier", licence_state.mode(doc))
    gh.set_output("cache-save", "true" if save else "false")


def read_licence(work):
    try:
        return licence_state.validate(_read_json(work, LICENCE)), None
    except FileNotFoundError:
        return None, "the licence step did not run (no licence.json); the run is free"
    except (OSError, ValueError, RecursionError):
        return None, "licence.json could not be read; the run is free"


def resolve_tier(work, tier):
    notes = ["%s: %s" % (e["step"], e["message"]) for e in read_errors(work)]
    lic, problem = read_licence(work)
    if problem:
        return "free", None, notes + [problem]
    if licence_state.mode(lic) != tier:
        return "free", None, notes + ["the tier given (%s) is not the licence state's (%s); the run is free"
                                      % (tier, lic["state"])]
    return tier, lic, notes


def cmd_scan(work, env, tier):
    tier, lic, notes = resolve_tier(work, tier)
    return run_scan(env, tier, lic, notes)


def cmd_cleanup(work, env):
    rt = env.get("RUNNER_TEMP") or ""
    if not rt:
        return
    rt = os.path.abspath(rt)
    w = os.path.abspath(work)
    if os.path.dirname(w) == rt and os.path.basename(w).startswith(WORK_PREFIX) and not os.path.islink(w):
        shutil.rmtree(w, ignore_errors=True)
    cache_dir = env.get("CS_CACHE_PATH") or ""
    if cache_dir and os.path.abspath(cache_dir) == os.path.join(rt, LICENCE_CACHE_DIRNAME) \
            and not os.path.islink(cache_dir):
        shutil.rmtree(cache_dir, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m wrapper")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("licence-prep", "licence", "scan", "cleanup"):
        sp = sub.add_parser(name)
        sp.add_argument("--work", required=True)
        if name == "scan":
            sp.add_argument("--tier", choices=TIERS, required=True)
    args = ap.parse_args(argv)
    env = os.environ
    try:
        if args.cmd == "scan":
            return cmd_scan(args.work, env, args.tier)
        {"licence-prep": cmd_licence_prep, "licence": cmd_licence, "cleanup": cmd_cleanup}[args.cmd](args.work, env)
        return 0
    except Exception as e:
        if args.cmd in ("licence-prep", "licence"):   # the key is in these steps' environment: no traceback
            record_error(args.work, args.cmd, "internal error (%s)" % type(e).__name__)
            return 0
        traceback.print_exc(file=sys.stderr)
        gh.warning("ComposeScope: internal error of the wrapper (%s)" % type(e).__name__, title=render.TITLE)
        if args.cmd == "cleanup":
            return 0
        return 2 if (env.get("CS_ON_ERROR") or "").strip() == "fail" else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(newline="\n")
    sys.exit(main())
