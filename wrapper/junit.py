"""Paid: JUnit XML from the reports (junit.xml). One test suite per file, one test case per class in the report.

A class whose verdict is "diff" (and that is not systematic) is a failure listing its findings; "undecidable" is
skipped with the reasons; "no_diff" and systematic classes pass. A file the CLI did not answer (input error or
internal error) is one test case with an error.
"""
import re
from xml.sax.saxutils import escape, quoteattr

FILE_NAME = "junit.xml"
_BAD = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _x(s):
    return escape(_BAD.sub("?", str(s)))


def _a(s):
    return quoteattr(_BAD.sub("?", str(s)))


def _class_key(c):
    m = re.match(r"^([A-Za-z]+)(\d*)$", c)
    return (m.group(1), int(m.group(2)) if m and m.group(2) else -1, c) if m else (c, -1, c)


def build(items):
    """items: [(workspace-relative path, result)]."""
    suites, total, fails, errs, skips = [], 0, 0, 0, 0
    for path, res in items:
        cases, s_f, s_e, s_s = [], 0, 0, 0
        if res["kind"] != "verdict":
            s_e += 1
            cases.append('    <testcase classname=%s name="read"><error message=%s/></testcase>'
                         % (_a(path), _a(res.get("message") or res["kind"])))
        else:
            rep = res["report"]
            by_class = {}
            for f in rep.get("findings") or []:
                by_class.setdefault(f.get("class"), []).append(f)
            for c in sorted(rep.get("classes") or {}, key=_class_key):
                v = rep["classes"][c]
                head = '    <testcase classname=%s name=%s>' % (_a(path), _a(c))
                if v.get("verdict") == "diff" and not v.get("systematic"):
                    s_f += 1
                    lines = ["line %s %s [%s] %s" % (f.get("line"), f.get("path"), f.get("rule"),
                                                     "; ".join("%s: %s" % kv for kv in sorted((f.get("engines") or {}).items())))
                             for f in by_class.get(c, [])]
                    cases.append(head + '<failure message=%s>%s</failure></testcase>'
                                 % (_a("%d difference(s)" % len(lines)), _x("\n".join(lines))))
                elif v.get("verdict") == "undecidable":
                    s_s += 1
                    why = "; ".join(v.get("reasons") or rep.get("reasons") or []) or "cannot decide"
                    cases.append(head + '<skipped message=%s/></testcase>' % _a(why))
                else:
                    cases.append(head + '</testcase>')
        total += len(cases)
        fails += s_f
        errs += s_e
        skips += s_s
        suites.append('  <testsuite name=%s tests="%d" failures="%d" errors="%d" skipped="%d">\n%s\n  </testsuite>'
                      % (_a(path), len(cases), s_f, s_e, s_s, "\n".join(cases)))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<testsuites name="ComposeScope" tests="%d" failures="%d" '
            'errors="%d" skipped="%d">\n%s\n</testsuites>\n' % (total, fails, errs, skips, "\n".join(suites)))
