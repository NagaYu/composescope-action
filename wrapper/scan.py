"""Scan one tree: select its Compose files, run the bundled CLI once per file, and give each file the exit code the
Action's inputs ask for. No licence logic here: the tier decides only what __main__ writes around it.

Per file (the CLI's answer -> the Action's code):

  report "no_diff"       0
  report "diff"          1
  report "undecidable"   `cannot-decide: warn` (default): 0 and a warning; `cannot-decide: fail`: 3
  input error            `on-input-error: fail` (default): 2; `warn`: 0 and a warning
                         (a listed file that is missing, a link, outside the tree; or the CLI's exit 64)
  internal               `on-error: warn` (default): 0 and a warning; `fail`: 2

The run's code is the heaviest over all files, in the order 2 > 1 > 3 > 0 (heaviest()).
"""
from . import launcher, selection

ORDER = (2, 1, 3, 0)


def heaviest(codes):
    codes = list(codes)
    for c in ORDER:
        if c in codes:
            return c
    return 0


def file_code(res, opts):
    if res["kind"] == "verdict":
        v = res["report"]["verdict"]
        if v == "diff":
            return 1
        if v == "undecidable":
            return 3 if opts["cannot_decide"] == "fail" else 0
        return 0
    if res["kind"] == "input-error":
        return 2 if opts["on_input_error"] == "fail" else 0
    return 2 if opts["on_error"] == "fail" else 0


def run_file(vendor, tree, rel, opts, python, environ):
    res = launcher.run(vendor, tree, rel, opts["podman"], opts["env_pairs"], opts["profiles"], opts["no_dotenv"],
                       python=python, environ=environ)
    res["path"] = rel
    return res


def scan_tree(vendor, tree, files_text, opts, python, environ):
    """{"files": [result ...], "over_limit": [...], "listed": bool}. Raises selection.InputError."""
    sel = selection.select(tree, files_text)
    results = []
    for rel in sel["files"]:
        why = sel["problems"].get(rel)
        if why:
            results.append({"path": rel, "kind": "input-error", "code": None, "stdout": b"", "report": None,
                            "message": why})
            continue
        results.append(run_file(vendor, tree, rel, opts, python, environ))
    return {"files": results, "over_limit": sel["over_limit"], "listed": sel["listed"]}


def counts(results):
    n = {"files": len(results), "differs": 0, "no_diff": 0, "undecidable": 0, "input_error": 0, "internal": 0,
         "findings": 0, "systematic": 0}
    for r in results:
        if r["kind"] == "verdict":
            rep = r["report"]
            n[{"diff": "differs", "no_diff": "no_diff", "undecidable": "undecidable"}[rep["verdict"]]] += 1
            n["findings"] += len(rep.get("findings") or [])
            n["systematic"] += len(rep.get("systematic") or [])
        elif r["kind"] == "input-error":
            n["input_error"] += 1
        else:
            n["internal"] += 1
    return n
