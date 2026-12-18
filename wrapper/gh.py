"""GitHub Actions plumbing: workflow commands, step outputs, job summary. Standard library only.

ComposeScope provenance: copied from the IsoCheck Action, `NagaYu/isocheck-action` `7818bc348cb1` (the file is the same
blob at the live `main`, `aba7af4`), file sha256
b573b2f331a1bbd180c37a4555f9e556c0674f6829a96799e6ba79329499d43d. Adapted for ComposeScope: this paragraph only (no code change).
Everything below this paragraph is IsoCheck's text; "IsoCheck" there names the product the code was adapted
for, and its section and J-numbers are IsoCheck's, RepoGrant's and FlagParity's designs.


Copied from the FlagParity build (../FlagBound/action/wrapper/gh.py), with one addition: `set_output` writes a
multi-line value with the documented `name<<DELIMITER` form (the `report-paths` output is newline-separated).
"""
import os
import sys


def _esc_data(s):
    return str(s).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _esc_prop(s):
    return _esc_data(s).replace(":", "%3A").replace(",", "%2C")


def command(name, message, **props):
    """Write one workflow command (::warning file=..,title=..::message). Values are escaped so that text taken
    from the customer's files (claim text, paths, target names) cannot end the command or start a new one."""
    p = ",".join("%s=%s" % (k, _esc_prop(v)) for k, v in props.items() if v is not None)
    sys.stdout.write("::%s%s::%s\n" % (name, (" " + p) if p else "", _esc_data(message)))
    sys.stdout.flush()


def warning(message, **props):
    command("warning", message, **props)


def error(message, **props):
    command("error", message, **props)


def notice(message, **props):
    command("notice", message, **props)


def set_output(name, value):
    path = os.environ.get("GITHUB_OUTPUT")
    if not path:
        return
    value = str(value)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        if "\n" in value or "\r" in value:
            delim = "ghadelimiter_" + os.urandom(16).hex()
            fh.write("%s<<%s\n%s\n%s\n" % (name, delim, value.replace("\r", ""), delim))
        else:
            fh.write("%s=%s\n" % (name, value))


def append_summary(text):
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not path:
        sys.stdout.write(text)
        return
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


_MD_SPECIAL = set("\\`*_[]|~$#")
_MD_ENTITY = {"&": "&amp;", "<": "&lt;", ">": "&gt;"}


def md(s):
    """Escape arbitrary text (from the customer's files) for GitHub-flavoured Markdown, for use inside a line
    (never at the start of one): emphasis, code, links, HTML, table cells, strikethrough, math and heading characters
    are backslash-escaped, &, < and > become HTML entities, and line breaks become spaces."""
    out = []
    for ch in str(s):
        if ch in "\r\n":
            out.append(" ")
        elif ch in _MD_ENTITY:
            out.append(_MD_ENTITY[ch])
        elif ch in _MD_SPECIAL:
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)
