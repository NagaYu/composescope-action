"""Paid: SARIF 2.1.0 from the reports (composescope.sarif). Built from the reports only, never from the files.

One rule per ComposeScope rule id that appears (for example `K19.env_passthrough_dotenv`), plus
`composescope.cannot-decide` for a file whose answer is *cannot decide*. One result per finding, at the line the
report gives, in the file's workspace-relative path ("/" separators). Systematic differences (K10) are not results.
In `mode: diff` each head result carries `baselineState`: "new" when the diff counts the finding as new, else
"unchanged".
"""
import json

from . import diff as D

FILE_NAME = "composescope.sarif"
SCHEMA_URI = "https://json.schemastore.org/sarif-2.1.0.json"
UNDECIDABLE_RULE = "composescope.cannot-decide"
INFO_URI = "https://github.com/NagaYu/composescope"


def _message(f):
    parts = ["%s: %s" % (k, v) for k, v in sorted((f.get("engines") or {}).items())]
    msg = "; ".join(parts) or (f.get("rule") or "difference")
    if f.get("condition"):
        msg += " (%s)" % f["condition"]
    return msg


def build(items, tool_version, new_keys=None):
    """items: [(workspace-relative path, result)]. new_keys: {path: multiset dict of new finding keys} in diff."""
    rules, results = {}, []
    for path, res in items:
        if res["kind"] != "verdict":
            continue
        rep = res["report"]
        pending = dict((new_keys or {}).get(path, {}))
        for f in rep.get("findings") or []:
            rid = f.get("rule") or f.get("class") or "difference"
            rules.setdefault(rid, {"id": rid, "name": rid, "shortDescription": {"text": rid},
                                   "properties": {"class": f.get("class")}})
            r = {"ruleId": rid, "level": "error", "message": {"text": _message(f)},
                 "locations": [{"physicalLocation": {"artifactLocation": {"uri": path},
                                                     "region": {"startLine": max(int(f.get("line") or 1), 1)}}}],
                 "properties": {"service": f.get("service"), "yamlPath": f.get("path"),
                                "evidence": list(f.get("evidence") or [])}}
            if new_keys is not None:
                k = D.finding_key(f)
                if pending.get(k):
                    pending[k] -= 1
                    r["baselineState"] = "new"
                else:
                    r["baselineState"] = "unchanged"
            results.append(r)
        if rep.get("verdict") == "undecidable":
            rules.setdefault(UNDECIDABLE_RULE, {"id": UNDECIDABLE_RULE, "name": "cannot-decide",
                                                "shortDescription": {"text": "ComposeScope cannot decide this file"}})
            results.append({"ruleId": UNDECIDABLE_RULE, "level": "warning",
                            "message": {"text": "; ".join(rep.get("reasons") or []) or "cannot decide"},
                            "locations": [{"physicalLocation": {"artifactLocation": {"uri": path}}}]})
    return {
        "$schema": SCHEMA_URI,
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": "ComposeScope", "version": tool_version, "informationUri": INFO_URI,
                                      "rules": [rules[k] for k in sorted(rules)]}},
                  "results": results}],
    }


def render(doc):
    return json.dumps(doc, sort_keys=True, ensure_ascii=False, indent=1) + "\n"
