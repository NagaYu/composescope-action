"""Paid `mode: diff`: did this pull request add a place where Docker Compose and podman-compose differ?

The base and head trees are scanned with the same options; files are paired by their tree-relative path. The
comparison uses the two reports only (never the files), and is written as composescope.diff/v1.

A finding's identity (finding_key) is its rule, its service, what it is about (`realised`) and what each engine
does (`engines`). The line and the YAML path are left out: an edit above a finding moves them without changing the
finding. Findings are compared as multisets (the same key twice is two findings).

Per file:
  status          "both" | "added" (head only) | "removed" (base only)
  new             findings in head that base does not have (for an added file: all of head's findings)
  resolved        findings in base that head does not have
  verdict         {"base": ..., "head": ...}: "no_diff" | "diff" | "undecidable" | "input-error" | "internal" | null
  became_undecidable   head is "undecidable" and base was not (an added file that cannot be decided counts)

Systematic differences (the naming separator, K10) are not compared: the CLI never counts them as *differs*.

Gate (`fail-on`):
  new-difference (default)  exit 1 when any file has a new finding
  none                      never: report only
  `fail-on-cannot-decide: true` also fails (exit 1) when a file became undecidable.
A head file's input error is the Action's input error (2, with `on-input-error: fail`); a base file's is a warning
only: the pull request did not bring it.
"""
import json

SCHEMA = "composescope.diff/v1"
FILE_NAME = "composescope-diff.json"
FAIL_ON = ("new-difference", "none")


def finding_key(f):
    return json.dumps([f.get("rule"), f.get("service"), f.get("realised"), f.get("engines")],
                      sort_keys=True, ensure_ascii=False)


def _state(res):
    if res is None:
        return None
    if res["kind"] == "verdict":
        return res["report"]["verdict"]
    return res["kind"]


def _findings(res):
    if res is None or res["kind"] != "verdict":
        return []
    return list(res["report"].get("findings") or [])


def _minus(a, b):
    """Findings of a whose keys are not matched one-for-one in b (in a's order)."""
    left = {}
    for f in b:
        k = finding_key(f)
        left[k] = left.get(k, 0) + 1
    out = []
    for f in a:
        k = finding_key(f)
        if left.get(k):
            left[k] -= 1
        else:
            out.append(f)
    return out


def _brief(f):
    """The finding as the diff records it; it keeps every field finding_key uses, so finding_key(_brief(f)) ==
    finding_key(f)."""
    return {"rule": f.get("rule"), "class": f.get("class"), "service": f.get("service"), "line": f.get("line"),
            "path": f.get("path"), "realised": f.get("realised"), "engines": f.get("engines"),
            "condition": f.get("condition")}


def compare(base_results, head_results):
    """The list of per-file entries, in head order, then base-only files in base order."""
    base = {r["path"]: r for r in base_results}
    head = {r["path"]: r for r in head_results}
    order = [r["path"] for r in head_results] + [r["path"] for r in base_results if r["path"] not in head]
    out = []
    for p in order:
        b, h = base.get(p), head.get(p)
        status = "both" if (b and h) else ("added" if h else "removed")
        hf, bf = _findings(h), _findings(b)
        new = _minus(hf, bf) if h is not None else []
        resolved = _minus(bf, hf) if b is not None else []
        bs, hs = _state(b), _state(h)
        out.append({
            "path": p,
            "status": status,
            "verdict": {"base": bs, "head": hs},
            "new": [_brief(f) for f in new],
            "resolved": [_brief(f) for f in resolved],
            "became_undecidable": hs == "undecidable" and bs != "undecidable",
        })
    return out


def gate(entries, fail_on, fail_on_cannot_decide):
    """'pass' or 'fail'."""
    if fail_on == "none":
        return "pass"
    if any(e["new"] for e in entries):
        return "fail"
    if fail_on_cannot_decide and any(e["became_undecidable"] for e in entries):
        return "fail"
    return "pass"


def document(entries, base_rel, head_rel, podman, fail_on, fail_on_cannot_decide, gate_result,
             base_over_limit=(), head_over_limit=()):
    return {
        "schema": SCHEMA,
        "base": base_rel,
        "head": head_rel,
        "podman": podman,
        "fail_on": fail_on,
        "fail_on_cannot_decide": bool(fail_on_cannot_decide),
        "gate": gate_result,
        "new_difference_count": sum(len(e["new"]) for e in entries),
        "resolved_count": sum(len(e["resolved"]) for e in entries),
        "became_undecidable_count": sum(1 for e in entries if e["became_undecidable"]),
        "over_limit": {"base": list(base_over_limit), "head": list(head_over_limit)},
        "files": entries,
    }


def render_json(doc):
    return json.dumps(doc, sort_keys=True, ensure_ascii=False, indent=1) + "\n"
