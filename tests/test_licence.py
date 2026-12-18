"""The licence steps: this build carries ComposeScope's own Polar identifiers (from v1.0.1), and the processes send
them, and only them, to a fake Polar server on 127.0.0.1 (a copy of the Action pointed at it); a build with the
identifiers unset still sends nothing and every run is free; and the copied state machine works end to end against
the fake server. No test sends a request to Polar."""
import json
import os
import socket
import unittest
from unittest import mock

import harness as H
import polar_fake as PF

from wrapper import __main__ as M
from wrapper import licence, licence_config, licence_state, polar


PRODUCTION_ORG = "0678842d-a066-46a8-a821-dbb478c11ab5"       # ComposeScope's Polar organisation
PRODUCTION_BENEFIT = "aa07b299-6535-44cb-be76-7dd5b370599e"   # its License Keys benefit


class Identifiers(unittest.TestCase):
    """The production identifiers ship in this build; a copy of the Action pointed at the fake server sends them."""

    def setUp(self):
        self.fake = PF.FakePolar()
        self.e = H.Env()
        self.e.action = H.action_copy(os.path.join(self.e.root, "action"), self.fake.base, unset=False)

    def tearDown(self):
        self.fake.close()
        self.e.close()

    def test_identifiers_are_set_in_this_build(self):
        self.assertEqual(licence_config.ORGANIZATION_ID, PRODUCTION_ORG)
        self.assertEqual(licence_config.BENEFIT_ID, PRODUCTION_BENEFIT)
        self.assertTrue(licence.identifiers_set(licence_config.ORGANIZATION_ID, licence_config.BENEFIT_ID))
        self.assertEqual(licence_config.BASE_URL, polar.PRODUCTION)
        self.assertEqual(licence_config.provider_ref(),
                         {"organization_id": PRODUCTION_ORG, "benefit_id": PRODUCTION_BENEFIT})
        self.assertNotIn(PRODUCTION_ORG, (PF.ORG, PF.BENEFIT, PF.OTHER_BENEFIT))
        self.assertNotIn(PRODUCTION_BENEFIT, (PF.ORG, PF.BENEFIT, PF.OTHER_BENEFIT))

    def test_the_copy_differs_only_in_the_endpoint(self):
        with open(os.path.join(H.ACTION, "wrapper", "licence_config.py"), encoding="utf-8") as fh:
            shipped = fh.read().splitlines()
        with open(os.path.join(self.e.action, "wrapper", "licence_config.py"), encoding="utf-8") as fh:
            copy = fh.read().splitlines()
        changed = [(a, b) for a, b in zip(shipped, copy) if a != b]
        self.assertEqual(len(shipped), len(copy))
        self.assertEqual(changed, [("BASE_URL = polar.PRODUCTION", "BASE_URL = %r" % self.fake.base)])

    def test_without_a_key_nothing_is_sent_as_a_process(self):
        rc, out, _, _ = self.e.step("licence-prep", extra={"CS_LICENCE_KEY": ""})
        self.assertEqual((out["cache-key"], out["cache-path"]), ("", ""))
        rc, out, _, _ = self.e.licence("")
        self.assertEqual(out["tier"], "free")
        self.assertEqual(H.load(os.path.join(self.e.work, "licence.json"))["state"], "FREE_NO_KEY")
        self.assertEqual(self.fake.requests, [])

    def test_a_key_is_sent_with_the_production_identifiers_as_a_process(self):
        good, other = PF.key("production-valid"), PF.key("production-other-benefit")
        self.fake.registry = {good: (PRODUCTION_ORG, PRODUCTION_BENEFIT), other: (PRODUCTION_ORG, PF.OTHER_BENEFIT)}
        self.fake.behaviours[good] = ("200", "2099-01-01T00:00:00Z")
        self.fake.behaviours[other] = ("200", "2099-01-01T00:00:00Z")
        rc, out, _, _ = self.e.step("licence-prep", extra={"CS_LICENCE_KEY": good})
        self.assertTrue(out["cache-key"].startswith(licence.CACHE_PREFIX))
        rc, out, stdout, stderr = self.e.licence(good)
        self.assertEqual(out["tier"], "paid")
        self.assertEqual(H.load(os.path.join(self.e.work, "licence.json"))["state"], "PAID_VERIFIED")
        self.assertNotIn(good, stdout + stderr)
        self.assertEqual(len(self.fake.requests), 1)
        self.assertEqual(self.fake.requests[0]["sent"],
                         {"organization_id": PRODUCTION_ORG, "benefit_id": PRODUCTION_BENEFIT})
        self.assertEqual(sorted(json.loads(self.fake.requests[0]["body"])), ["benefit_id", "key", "organization_id"])
        rc, out, _, _ = self.e.licence(other)   # a key of another benefit of the organisation opens nothing
        self.assertEqual(out["tier"], "free")
        self.assertEqual(H.load(os.path.join(self.e.work, "licence.json"))["state"], "FREE_INVALID")


class Unconfigured(unittest.TestCase):
    """With licence_config's identifiers None, a key opens nothing and nothing is sent (IsoCheck §9.1). This build has
    them set, so the state is made in memory, or in a copy of the Action for a real process."""

    def test_a_key_gives_free_unconfigured_as_a_process(self):
        fake = PF.FakePolar()
        e = H.Env()
        try:
            e.action = H.action_copy(os.path.join(e.root, "action"), fake.base, unset=True)
            rc, out, stdout, stderr = e.step("licence-prep", extra={"CS_LICENCE_KEY": "any-key"})
            self.assertEqual((out["cache-key"], out["cache-path"]), ("", ""))
            rc, out, stdout, stderr = e.licence("any-key")
            self.assertEqual(out["tier"], "free")
            self.assertEqual(H.load(os.path.join(e.work, "licence.json"))["state"], "FREE_UNCONFIGURED")
            self.assertNotIn("any-key", stdout + stderr)
            H.write(e.ws, "compose.yml", H.PLAIN)
            rc, out, _, _ = e.scan("paid")   # a forged tier is checked against licence.json
            self.assertEqual(out["licence-state"], "")
            self.assertEqual(out["sarif-path"], "")
            self.assertEqual(fake.requests, [])
        finally:
            fake.close()
            e.close()

    def test_nothing_is_sent(self):
        def no_network(*a, **k):
            raise AssertionError("network used")
        with mock.patch.object(licence_config, "ORGANIZATION_ID", None), \
                mock.patch.object(licence_config, "BENEFIT_ID", None), \
                mock.patch.object(socket, "create_connection", no_network), \
                mock.patch.object(socket.socket, "connect", no_network), \
                mock.patch.object(polar.PolarAdapter, "validate", no_network):
            doc, save = licence.run("some-key", "", "", licence_config.adapter(), licence_config.provider_ref())
        self.assertEqual(doc["state"], "FREE_UNCONFIGURED")
        self.assertFalse(save)


class Configured(unittest.TestCase):
    """The copied licence code with test identifiers and the fake server (as the IsoCheck tests do)."""

    def setUp(self):
        self.fake = PF.FakePolar()
        self.e = H.Env()
        self.patches = [mock.patch.object(licence_config, "ORGANIZATION_ID", PF.ORG),
                        mock.patch.object(licence_config, "BENEFIT_ID", PF.BENEFIT),
                        mock.patch.object(licence_config, "adapter", lambda: polar.PolarAdapter(self.fake.base))]
        for p in self.patches:
            p.start()
        self.env = {"GITHUB_OUTPUT": os.path.join(self.e.root, "o.txt"), "RUNNER_TEMP": self.e.rt,
                    "CS_REPOSITORY": "owner/proj"}

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.fake.close()
        self.e.close()

    def run_licence(self, key, extra=None):
        env = dict(self.env, CS_LICENCE_KEY=key, **(extra or {}))
        with mock.patch.dict(os.environ, {"GITHUB_OUTPUT": env["GITHUB_OUTPUT"]}):
            M.cmd_licence(self.e.work, env)
        return H.load(os.path.join(self.e.work, "licence.json")), H.read_outputs(env["GITHUB_OUTPUT"])

    def test_valid_key_is_paid(self):
        k = PF.key("valid")
        self.fake.behaviours[k] = ("200", "2099-01-01T00:00:00Z")
        doc, out = self.run_licence(k)
        self.assertEqual(doc["state"], "PAID_VERIFIED")
        self.assertEqual(out["tier"], "paid")
        self.assertEqual(len(self.fake.requests), 1)
        body = json.loads(self.fake.requests[0]["body"])
        self.assertEqual(sorted(body), ["benefit_id", "key", "organization_id"])
        self.assertEqual(self.fake.requests[0]["headers"]["user-agent"], "composescope-action")
        self.assertNotIn(PF.EMAIL, json.dumps(doc))

    def test_unknown_key_is_free_invalid(self):
        doc, out = self.run_licence(PF.key("unknown"))
        self.assertEqual(doc["state"], "FREE_INVALID")
        self.assertEqual(out["tier"], "free")

    def test_fork_pull_request_sends_nothing(self):
        k = PF.key("valid")
        self.fake.behaviours[k] = ("200", "2099-01-01T00:00:00Z")
        doc, out = self.run_licence(k, {"CS_PR_HEAD_REPO": "someone/fork"})
        self.assertEqual(doc["state"], "FREE_NO_KEY")
        self.assertEqual(self.fake.requests, [])

    def test_unreachable_service_fails_open(self):
        k = PF.key("valid")
        self.fake.close()
        doc, out = self.run_licence(k)
        self.assertEqual(doc["state"], "PAID_UNVERIFIED")
        self.fake = PF.FakePolar()   # for tearDown


class Copied(unittest.TestCase):
    def test_names_are_composescope(self):
        self.assertEqual(licence.CACHE_SCHEMA, "composescope.licence-cache/v1")
        self.assertEqual(licence.CACHE_PREFIX, "composescope-lic-v1-")
        self.assertEqual(licence.CACHE_DIRNAME, M.LICENCE_CACHE_DIRNAME)
        self.assertEqual(licence_state.SCHEMA, "composescope.licence-state/v1")
        self.assertEqual(polar.USER_AGENT, "composescope-action")


if __name__ == "__main__":
    unittest.main()
