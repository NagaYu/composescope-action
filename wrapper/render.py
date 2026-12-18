"""Job summary and annotations. Every piece of text that comes from the customer's files (paths, values, conditions,
reasons) goes through gh.md in the summary and through gh's escaping in workflow commands.

The summary is capped: at most MAX_DETAIL findings are written out in full; the rest are counted, and are in the
reports. Annotations: one per finding (`error` when the run gates on it, `warning` in a report-only run) and one
`warning` per file that cannot be decided; none for systematic differences. GitHub itself shows only a limited
number of annotations per step; the rest stay in the log.
"""
from . import gh

MAX_DETAIL = 200
TITLE = "ComposeScope"

STATE_TEXT = {
    "FREE_NO_KEY": "no licence key was given (or the run is for a pull request from a fork)",
    "FREE_INVALID": "the licence service said the key is not valid",
    "FREE_EXPIRED": "the licence expired and its 14-day grace period has ended",
    "FREE_UNCONFIGURED": "this build of the Action is not set up for sale yet, so every run is free and nothing is sent",
    "PAID_CACHED": "licence confirmed in the last 24 hours (cached)",
    "PAID_VERIFIED": "licence confirmed on this run",
    "PAID_EXPIRY_GRACE": "the licence has expired; paid features stay on during the 14-day grace period",
    "PAID_UNVERIFIED": "the licence service could not be reached; paid features stay on for this run (fail-open)",
}
LABEL = {"diff": "differs", "no_diff": "no difference", "undecidable": "cannot decide",
         "input-error": "input error", "internal": "not checked (internal error)"}


def ws_path(tree_rel, rel):
    return rel if not tree_rel else tree_rel.rstrip("/") + "/" + rel


def state_of(res):
    return res["report"]["verdict"] if res["kind"] == "verdict" else res["kind"]


def band(tier, lic, notes):
    state = lic["state"] if lic else None
    lines = ["## ComposeScope", ""]
    if tier == "paid":
        s = "Licence: **%s** (%s)." % (state, STATE_TEXT.get(state, ""))
        if lic.get("expires_at"):
            s += " Expires %s." % lic["expires_at"][:10]
        if lic.get("expiry_notice_days") is not None:
            s += " The licence expires in %d day(s); licences do not renew: buy a new key and replace the secret." \
                 % lic["expiry_notice_days"]
        lines.append(s)
    else:
        why = STATE_TEXT.get(state, "the licence state could not be read") if state else \
            "the licence state could not be read"
        lines.append("Free tier (%s: %s). A licence adds the pull-request diff (`mode: diff`), the organisation-wide "
                     "scan (`mode: org`), SARIF and JUnit." % (state or "no state", why))
    for n in notes:
        lines.append("")
        lines.append("> " + gh.md(n))
    lines.append("")
    return "\n".join(lines) + "\n"


def compared_line(results):
    for r in results:
        if r["kind"] == "verdict":
            packs = r["report"].get("packs") or []
            return "Compared: " + " vs ".join("%s (pack `%s…`)" % (gh.md(p["id"]), p["sha256"][:12]) for p in packs)
    return ""


def table(results, tree_rel):
    lines = ["| # | File | Result | Differences | Systematic |", "|---|---|---|---|---|"]
    for n, r in enumerate(results, 1):
        st = state_of(r)
        nf = len(r["report"].get("findings") or []) if r["kind"] == "verdict" else ""
        ns = len(r["report"].get("systematic") or []) if r["kind"] == "verdict" else ""
        lines.append("| %d | %s | %s | %s | %s |" % (n, gh.md(ws_path(tree_rel, r["path"])), LABEL.get(st, st), nf, ns))
    return "\n".join(lines) + "\n"


def details(results, tree_rel):
    out, shown, hidden = [], 0, 0
    for r in results:
        st = state_of(r)
        if st in ("no_diff",):
            continue
        out.append("")
        out.append("### %s: %s" % (gh.md(ws_path(tree_rel, r["path"])), LABEL.get(st, st)))
        if r["kind"] != "verdict":
            out.append("")
            out.append(gh.md(r.get("message") or st))
            continue
        rep = r["report"]
        for reason in rep.get("reasons") or []:
            out.append("- cannot decide because: " + gh.md(reason))
        for f in rep.get("findings") or []:
            if shown >= MAX_DETAIL:
                hidden += 1
                continue
            shown += 1
            out.append("- line %s %s **%s**" % (f.get("line"), gh.md(f.get("path") or ""), gh.md(f.get("rule") or "")))
            for eid, v in sorted((f.get("engines") or {}).items()):
                out.append("  - %s: %s" % (gh.md(eid), gh.md(v)))
            if f.get("condition"):
                out.append("  - condition: " + gh.md(f["condition"]))
            if f.get("evidence"):
                out.append("  - evidence: " + gh.md(", ".join(f["evidence"])))
        if rep.get("systematic"):
            out.append("- systematic differences (naming separator): %d (in the report)" % len(rep["systematic"]))
    if hidden:
        out.append("")
        out.append("%d more difference(s) are not shown here; every one is in the reports." % hidden)
    return "\n".join(out) + "\n" if out else ""


def assumptions(results):
    for r in results:
        if r["kind"] == "verdict" and r["report"].get("assumptions"):
            return "\nAssumptions: " + " / ".join(gh.md(a) for a in r["report"]["assumptions"]) + "\n"
    return ""


def scan_summary(results, tree_rel, over_limit, heading=None):
    parts = []
    if heading:
        parts.append("\n### " + heading + "\n\n")
    if not results:
        parts.append("No Compose file was found (discovery looks for compose.yaml, compose.yml, docker-compose.yaml "
                     "and docker-compose.yml; list other files in `files`).\n")
        return "".join(parts)
    cl = compared_line(results)
    if cl:
        parts.append(cl + "\n\n")
    parts.append(table(results, tree_rel))
    parts.append(details(results, tree_rel))
    if over_limit:
        parts.append("\n%d more file(s) were not checked (over the limit of the run): %s\n"
                     % (len(over_limit), ", ".join(gh.md(ws_path(tree_rel, p)) for p in over_limit[:20])
                        + (" …" if len(over_limit) > 20 else "")))
    parts.append(assumptions(results))
    return "".join(parts)


def annotate(results, tree_rel, gating):
    for r in results:
        path = ws_path(tree_rel, r["path"])
        if r["kind"] != "verdict":
            gh.warning("%s: %s" % (LABEL.get(r["kind"], r["kind"]), r.get("message") or ""), file=path,
                       title=TITLE)
            continue
        rep = r["report"]
        for f in rep.get("findings") or []:
            msg = "; ".join("%s: %s" % kv for kv in sorted((f.get("engines") or {}).items()))
            if f.get("condition"):
                msg += " (%s)" % f["condition"]
            (gh.error if gating else gh.warning)(msg, file=path, line=str(f.get("line") or 1),
                                                 title="%s %s" % (TITLE, f.get("rule") or ""))
        if rep.get("verdict") == "undecidable":
            gh.warning("cannot decide: " + "; ".join(rep.get("reasons") or []), file=path, title=TITLE)
