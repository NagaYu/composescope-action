"""Which Compose files of a tree are checked: the `files` input, or discovery.

ComposeScope checks one Compose file at a time (a file pulled in by `include` or `extends` makes the result *cannot
decide*; it is never merged). So the unit here is a file, not a set of layers.

`files` (one path per line, relative to the tree root; blank lines ignored): checked in the order written. These are
input errors of the Action (nothing runs, exit 2): an absolute path, a path with a `..` part, a backslash, a path
listed twice. A listed file that does not exist, is not a regular file, is a symbolic link, or resolves outside the
tree is that file's own input error (recorded, the others still run).

Discovery (when `files` is empty): every file named exactly `compose.yaml`, `compose.yml`, `docker-compose.yaml` or
`docker-compose.yml` (case included), anywhere in the tree, in path order (byte order of the "/"-separated path).
Directories named `.git` and `node_modules` are not entered, and neither are symbolic links (to directories or
files). At most MAX_FILES files are checked; the rest are recorded as `over-limit` (in path order).

Override files (`compose.override.yaml` and the like), and Compose files with other names, are not discovered: list
them in `files`. ComposeScope checks such a file on its own, not merged with the file it overrides.
"""
import os
import posixpath

NAMES = ("compose.yaml", "compose.yml", "docker-compose.yaml", "docker-compose.yml")
SKIP_DIRS = (".git", "node_modules")
MAX_FILES = 100


class InputError(ValueError):
    pass


def parse_files(text):
    """The `files` input as a list of tree-relative "/" paths. Raises InputError (an input error of the Action)."""
    out, seen = [], set()
    for n, raw in enumerate((text or "").splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        if "\\" in line:
            raise InputError("files line %d: use / as the separator, not \\: %r" % (n, line))
        if line.startswith("/") or (len(line) > 1 and line[1] == ":"):
            raise InputError("files line %d: the path must be relative to the tree root: %r" % (n, line))
        parts = [p for p in line.split("/") if p not in ("", ".")]
        if not parts:
            raise InputError("files line %d: not a file path: %r" % (n, line))
        if ".." in parts:
            raise InputError("files line %d: the path must stay inside the tree (no ..): %r" % (n, line))
        rel = "/".join(parts)
        if rel in seen:
            raise InputError("files line %d: %s is listed twice" % (n, rel))
        seen.add(rel)
        out.append(rel)
    return out


def check_listed(tree, rel):
    """None when the listed file can be given to the CLI, else the reason it cannot (that file's input error)."""
    full = os.path.join(tree, *rel.split("/"))
    cur = tree
    for part in rel.split("/"):
        cur = os.path.join(cur, part)
        if os.path.islink(cur):
            return "%s: a symbolic link is not followed" % rel
    if not os.path.exists(full):
        return "%s: no such file in the tree" % rel
    if not os.path.isfile(full):
        return "%s: not a regular file" % rel
    real_tree = os.path.realpath(tree)
    real = os.path.realpath(full)
    if os.path.commonpath([real_tree, real]) != real_tree:
        return "%s: resolves outside the tree" % rel
    return None


def discover(tree):
    """(files in path order, at most MAX_FILES; the rest, over the limit)."""
    found = []
    for dirpath, dirnames, filenames in os.walk(tree, followlinks=False):
        keep = []
        for d in dirnames:
            if d in SKIP_DIRS or os.path.islink(os.path.join(dirpath, d)):
                continue
            keep.append(d)
        dirnames[:] = sorted(keep)
        rel_dir = os.path.relpath(dirpath, tree)
        rel_dir = "" if rel_dir == "." else rel_dir.replace(os.sep, "/")
        for name in filenames:
            if name in NAMES:
                full = os.path.join(dirpath, name)
                if os.path.islink(full) or not os.path.isfile(full):
                    continue
                found.append(posixpath.join(rel_dir, name) if rel_dir else name)
    found.sort(key=lambda s: s.encode("utf-8", "surrogateescape"))
    return found[:MAX_FILES], found[MAX_FILES:]


def select(tree, files_text):
    """{"files": [rel ...], "listed": bool, "over_limit": [rel ...], "problems": {rel: reason}}.
    Raises InputError for a bad `files` input."""
    listed = parse_files(files_text)
    if listed:
        over = listed[MAX_FILES:]
        listed = listed[:MAX_FILES]
        problems = {}
        for rel in listed:
            why = check_listed(tree, rel)
            if why:
                problems[rel] = why
        return {"files": listed, "listed": True, "over_limit": over, "problems": problems}
    files, over = discover(tree)
    return {"files": files, "listed": False, "over_limit": over, "problems": {}}
