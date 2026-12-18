"""Paid `mode: org`: scan repositories the workflow has already checked out (the Action never clones or fetches).

`repos` (one path per line) and `repos-file` (a file in the workspace, one path per line; blank lines and lines
starting with # skipped) are pooled. Each path is relative to the workspace. Repositories are scanned in path order,
at most `max-repos`, each with the same selection rules and options as `mode: scan`. Written as
composescope.org-scan/v1.

An entry that cannot be scanned is recorded with a reason and the others go on:
  absolute-path, outside-workspace, not-a-directory, duplicate, no-file, over-max-repos.
Two entries of which one is inside the other are an input error of the Action (nothing runs, exit 2).
"""
import json
import os

SCHEMA = "composescope.org-scan/v1"
FILE_NAME = "composescope-org.json"
FAIL_ON = ("none", "differs")


class InputError(ValueError):
    pass


def read_list(repos_text, repos_file_text):
    out = []
    for text in (repos_text or "", repos_file_text or ""):
        for line in text.splitlines():
            s = line.strip()
            if s and not s.startswith("#"):
                out.append(s)
    return out


def resolve(ws, raw_entries):
    """(ordered [(rel, abs)], skipped [{path, reason}]). Raises InputError for nested entries."""
    ok, skipped, seen = [], [], set()
    real_ws = os.path.realpath(ws)
    for raw in raw_entries:
        if os.path.isabs(raw) or raw.startswith("/") or "\\" in raw:
            skipped.append({"path": raw, "reason": "absolute-path"})
            continue
        full = os.path.realpath(os.path.join(ws, raw))
        if os.path.commonpath([real_ws, full]) != real_ws or full == real_ws:
            skipped.append({"path": raw, "reason": "outside-workspace"})
            continue
        rel = os.path.relpath(full, real_ws).replace(os.sep, "/")
        if rel in seen:
            skipped.append({"path": raw, "reason": "duplicate"})
            continue
        if not os.path.isdir(full):
            skipped.append({"path": raw, "reason": "not-a-directory"})
            continue
        seen.add(rel)
        ok.append((rel, full))
    ok.sort(key=lambda e: e[0].encode("utf-8", "surrogateescape"))
    for i, (a, _) in enumerate(ok):
        for b, _ in ok[i + 1:]:
            if b.startswith(a + "/"):
                raise InputError("repos: %s is inside %s; list repositories that do not contain each other" % (b, a))
    return ok, skipped


def document(repos, skipped, podman, fail_on, gate_result):
    return {"schema": SCHEMA, "podman": podman, "fail_on": fail_on, "gate": gate_result,
            "repos": repos, "skipped": skipped}


def render_json(doc):
    return json.dumps(doc, sort_keys=True, ensure_ascii=False, indent=1) + "\n"
