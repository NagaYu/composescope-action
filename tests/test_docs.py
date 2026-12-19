"""The published wording: applicability sentences (pinned), price, disclosures, contact, action.yml consistency,
and the Polar product text (private, in ../business/, skipped when absent)."""
import os
import re
import sys
import unittest

import harness as H

from wrapper import __main__ as M
from wrapper import licence_config

ROOT = H.ACTION
BUSINESS = os.path.join(os.path.dirname(ROOT), "business", "POLAR-PRODUCT.md")
PUBLIC_README = os.path.join(os.path.dirname(ROOT), "README.md")

# Pinned. Changing them means a new terms version / a new first version: change these constants on purpose.
EULA_APPLIES = ("This licence applies to the ComposeScope Action published in `NagaYu/composescope-action`, from its "
                "first published version, `v1.0.0`.")
TERMS_APPLIES = ("These terms apply to licence keys for the ComposeScope Action published in "
                 "`NagaYu/composescope-action`, from its first published version, `v1.0.0`.")
TERMS_VERSION = ("Terms version: 2, published with the ComposeScope Action `v1.0.3` (version 1 was published with "
                 "`v1.0.0`).")
PRODUCT = "ComposeScope CI Licence (12 months)"
# The version in the README's Versions table (v1.0.1: the sales start; v1.0.2: the Marketplace listing; v1.0.3: the
# detector 0.5.0, paid terms version 2), and the
# Polar checkout in its price line.
CURRENT_VERSION = "v1.0.3"
CHECKOUT_URL = "https://buy.polar.sh/polar_cl_Sz2gzxPTYgcEl4IAnysmVV2ucRYoz9StSqVCm2dSrRz"
NOT_ON_SALE = ("not on sale", "sales have not started", "will be given here", "will be sold", "not for sale",
               "not sold yet", "identifiers of this build are not set", "polar identifiers are unset")
PORTFOLIO = "https://nagayu-portfolio.nagayu.workers.dev/en"
DOCS = ("README.md", "EULA.md", "LICENSE-PAID-TERMS.md", "THIRD_PARTY.md", "DEVELOPMENT.md", "action.yml")
# GitHub's branding.icon list omits these Feather icons (docs.github.com, metadata syntax, read 2026-12-18).
OMITTED_ICONS = {"coffee", "columns", "divide-circle", "divide-square", "divide", "frown", "hexagon", "key", "meh",
                 "mouse-pointer", "smile", "tool", "x-octagon"}
COLORS = {"white", "black", "yellow", "blue", "green", "orange", "red", "purple", "gray-dark"}


def read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
        return fh.read()


def flat(text):
    """Markdown text as one line: quote markers and line breaks removed, runs of spaces collapsed."""
    text = re.sub(r"(?m)^>\s?", "", text)
    return re.sub(r"\s+", " ", text).strip()


def section(text, heading):
    m = re.search(r"(?ms)^#+ %s\n(.*?)(?=^#+ |\Z)" % re.escape(heading), text)
    if not m:
        raise AssertionError("no section %r" % heading)
    return m.group(1)


def block(text, name):
    m = re.search(r"<!-- BEGIN %s -->\n(.*?)<!-- END %s -->" % (name, name), text, re.S)
    if not m:
        raise AssertionError("no block %r" % name)
    return m.group(1)


def action_yml():
    sys.path.insert(0, H.VENDOR)
    try:
        import yaml
    finally:
        sys.path.remove(H.VENDOR)
    return yaml.safe_load(read("action.yml"))


class Applicability(unittest.TestCase):
    def test_eula_sentence(self):
        self.assertTrue(flat(read("EULA.md")).startswith(
            "# ComposeScope Action — Free Use Licence " + EULA_APPLIES), flat(read("EULA.md"))[:200])

    def test_paid_terms_sentence_and_version(self):
        t = flat(read("LICENSE-PAID-TERMS.md"))
        self.assertTrue(t.startswith("# ComposeScope Action — Paid Licence Terms " + TERMS_APPLIES), t[:200])
        self.assertIn(TERMS_VERSION, read("LICENSE-PAID-TERMS.md"))
        self.assertIn('product "%s"' % PRODUCT, t)

    def test_first_version_is_named_consistently(self):
        self.assertIn("Its first published version is `v1.0.0`", flat(read("README.md")))
        self.assertIn("| This Action | `%s` (major tag `v1`)" % CURRENT_VERSION, read("README.md"))
        for name in ("THIRD_PARTY.md", "DEVELOPMENT.md"):
            self.assertIn("first published version `v1.0.0`", flat(read(name)), name)


@unittest.skipUnless(os.path.exists(BUSINESS), "the private Polar text (../business/POLAR-PRODUCT.md) is not here")
class PolarText(unittest.TestCase):
    def setUp(self):
        with open(BUSINESS, encoding="utf-8") as fh:
            self.text = fh.read()

    def test_applicability_is_the_documents_sentences(self):
        a = flat(block(self.text, "applicability"))
        self.assertIn(TERMS_APPLIES, a)
        self.assertIn(EULA_APPLIES, a)
        self.assertIn("LICENSE-PAID-TERMS.md", a)
        self.assertIn("EULA.md", a)

    def test_product_name(self):
        self.assertEqual(block(self.text, "product-name").strip(), PRODUCT)

    def test_description(self):
        d = flat(block(self.text, "description"))
        for p in ("US$240 per GitHub account", "12 months", "no automatic renewal", "refund within 14 days",
                  "4/176", "does not meet the < 1% reference threshold", "conditional GO",
                  "\"Cannot decide\" is not a pass", "The price is set to test demand"):
            self.assertIn(p, d)
        self.assertNotIn("audit", d.lower())   # Polar sells the CI licence only (AUP: no human services)
        self.assertNotRegex(d, r"[\w.+-]+@[\w-]+\.[\w.]+")


class Wording(unittest.TestCase):
    def test_price_everywhere(self):
        self.assertIn("US$240 per GitHub account for 12 months, a single payment that does not renew automatically",
                      flat(read("README.md")))
        self.assertIn("The price is US$240, paid once. **The licence does not renew automatically**",
                      flat(read("LICENSE-PAID-TERMS.md")))
        self.assertIn("Within **14 days** of purchase", read("LICENSE-PAID-TERMS.md"))

    def test_on_sale_with_the_identifiers_set(self):
        self.assertIsNotNone(licence_config.ORGANIZATION_ID)
        self.assertIsNotNone(licence_config.BENEFIT_ID)
        paid = flat(section(read("README.md"), "Free and paid"))
        self.assertIn("Licence keys are sold through Polar, the merchant of record. Buy a licence key: <%s>."
                      % CHECKOUT_URL, paid)
        self.assertRegex(CHECKOUT_URL, r"^https://buy\.polar\.sh/polar_cl_[A-Za-z0-9]+$")
        self.assertEqual(read("README.md").count(CHECKOUT_URL), 1)
        self.assertEqual(read("README.md").count("buy.polar.sh"), 1)
        self.assertIn("**The Polar organisation and benefit identifiers of this build are set** "
                      "(`wrapper/licence_config.py`)", flat(read("README.md")))
        for name in ("EULA.md", "LICENSE-PAID-TERMS.md", "THIRD_PARTY.md", "action.yml"):
            self.assertNotIn("buy.polar.sh", read(name), name)

    def test_no_not_on_sale_wording(self):
        # DEVELOPMENT.md keeps the sales-start conditions, which quote the old wording
        for name in ("README.md", "EULA.md", "LICENSE-PAID-TERMS.md", "THIRD_PARTY.md", "action.yml"):
            low = flat(read(name)).lower()
            for phrase in NOT_ON_SALE:
                with self.subTest(doc=name, phrase=phrase):
                    self.assertNotIn(phrase, low)

    def test_terms_keep_the_first_version(self):
        # the EULA and the paid terms still apply from v1.0.0 (pinned applicability sentences); the EULA names no
        # later version. Paid terms version 2 (v1.0.3) names v1.0.3 only in its version line, the definition of the
        # bundled detector (§1.2) and the bundled schema (§14).
        self.assertNotIn(CURRENT_VERSION, read("EULA.md"))
        lines = [l for l in read("LICENSE-PAID-TERMS.md").splitlines() if CURRENT_VERSION in l]
        self.assertEqual(len(lines), 3, lines)
        self.assertTrue(lines[0].startswith("Terms version: 2, "), lines[0])
        self.assertIn("0.4.x (Action `v1.0.0` to `v1.0.2`) or 0.5.x (from `v1.0.3`)", flat(read("LICENSE-PAID-TERMS.md")))

    def test_bundled_schema_is_attributed(self):
        # detector 0.5.0 bundles the compose-spec schema (compose-go v2.17.0, Apache-2.0) with its LICENSE and NOTICE
        spec = os.path.join(H.VENDOR, "composescope", "spec")
        self.assertEqual(sorted(os.listdir(spec)), ["LICENSE", "NOTICE", "compose-spec.v2.17.0.json"])
        with open(os.path.join(spec, "LICENSE"), encoding="utf-8") as fh:
            self.assertIn("Apache License", fh.read(200))
        with open(os.path.join(spec, "NOTICE"), encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "The Compose Specification\nCopyright 2020 The Compose Specification Authors\n")
        for name, sec in (("EULA.md", "1. What this licence is for"), ("LICENSE-PAID-TERMS.md", "14. Third-party material")):
            s = flat(section(read(name), sec))
            for p in ("Compose Specification schema", "compose-go v2.17.0", "Apache License 2.0",
                      "`vendor/composescope/spec/LICENSE` and `NOTICE`"):
                self.assertIn(p, s, (name, p))
        third = read("THIRD_PARTY.md")
        self.assertIn("| `vendor/composescope/spec/compose-spec.v2.17.0.json` |", third)
        self.assertIn("49eb9a1e1de41315949f302f8e6221bb42acd6038977f7c0974e38596ec4cdf6", third)

    def test_disclosures_are_kept(self):
        r = flat(read("README.md"))
        for p in ("**4/176 = 2.27% (Wilson 95%: 0.89–5.70%)**", "the miss rate **does not meet** the < 1% reference "
                  "threshold", "The recorded outcome is **conditional GO**", "Both intervals still cross their "
                  "thresholds", "*Cannot decide* is not a pass", "a reported difference is not a claim that either "
                  "tool has a bug", "no public price for a comparable cross-tool Compose audit has been found"):
            self.assertIn(p, r)

    @unittest.skipUnless(os.path.exists(PUBLIC_README), "the public README is not here")
    def test_figures_are_the_public_readmes(self):
        with open(PUBLIC_README, encoding="utf-8") as fh:
            pub = fh.read()
        rows = [l for l in section(read("README.md"), "How well it works").splitlines()
                if l.startswith("| ") and not l.startswith("| |") and "---" not in l]
        self.assertGreaterEqual(len(rows), 8)
        for row in rows:
            cells = [c.strip() for c in row.strip("|").split("|")]
            for c in cells[1:]:
                if re.search(r"\d", c):
                    self.assertIn(c.replace("**", ""), pub.replace("**", ""), row)

    def test_contact_is_the_portfolio_only(self):
        self.assertIn(PORTFOLIO, section(read("README.md"), "Limits"))
        self.assertIn(PORTFOLIO, section(read("EULA.md"), "9. Contact"))
        for name in DOCS:
            self.assertNotRegex(read(name), r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}", name)
        for dp, _, fn in os.walk(os.path.join(ROOT, "wrapper")):
            for n in fn:
                with open(os.path.join(dp, n), encoding="utf-8") as fh:
                    self.assertNotRegex(fh.read(), r"[\w.+-]+@[\w-]+\.[A-Za-z]{2,}", n)

    def test_marketplace_statement(self):
        # v1.0.2: listed on GitHub Marketplace; README "Limits" and EULA §8 changed in the same commit
        self.assertNotIn("not listed on GitHub Marketplace", read("README.md"))
        self.assertEqual(flat(section(read("EULA.md"), "8. GitHub Marketplace")),
                         "The Action is listed on GitHub Marketplace.")


class ActionYml(unittest.TestCase):
    def setUp(self):
        self.a = action_yml()

    def test_branding(self):
        b = self.a["branding"]
        self.assertEqual(b, {"icon": "layers", "color": "orange"})
        self.assertNotIn(b["icon"], OMITTED_ICONS)
        self.assertIn(b["color"], COLORS)

    def test_name_and_description(self):
        self.assertEqual(self.a["name"], "ComposeScope")
        self.assertLessEqual(len(self.a["description"]), 125)

    def test_inputs_reach_the_wrapper(self):
        steps = {s["id"]: s for s in self.a["runs"]["steps"]}
        scan_env = steps["scan"]["env"]
        for k, var in M.ENV.items():
            self.assertIn(var, scan_env, k)
            self.assertEqual(scan_env[var], "${{ inputs.%s }}" % k.replace("_", "-"), k)
        for k in self.a["inputs"]:
            if k == "licence-key":
                self.assertEqual(steps["licence"]["env"]["CS_LICENCE_KEY"], "${{ inputs.licence-key }}")
                self.assertNotIn("CS_LICENCE_KEY", scan_env)
                continue
            self.assertIn("${{ inputs.%s }}" % k, scan_env.values(), k)

    def test_readme_lists_every_input_and_output(self):
        r = section(read("README.md"), "Inputs")
        for k in self.a["inputs"]:
            self.assertIn("| `%s` |" % k, r, k)
        o = section(read("README.md"), "Outputs")
        for k in self.a["outputs"]:
            self.assertIn("`%s`" % k, o, k)


if __name__ == "__main__":
    unittest.main()
