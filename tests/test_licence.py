"""The licence steps: this build is unconfigured (nothing is sent, every run is free), and the copied state machine
still works end to end against the fake Polar server once identifiers are set (in memory only)."""
import json
import os
import socket
import unittest
from unittest import mock

import harness as H
import polar_fake as PF

from wrapper import __main__ as M
from wrapper import licence, licence_config, licence_state, polar


class Unconfigured(unittest.TestCase):
    """While licence_config's identifiers are None, a key opens nothing and nothing is sent (IsoCheck §9.1)."""

    def test_identifiers_are_unset_in_this_build(self):
        self.assertIsNone(licence_config.ORGANIZATION_ID)
        self.assertIsNone(licence_config.BENEFIT_ID)
        self.assertEqual(licence_config.BASE_URL, polar.PRODUCTION)

    def test_a_key_gives_free_unconfigured_as_a_process(self):
        e = H.Env()
        try:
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
        finally:
            e.close()

    def test_nothing_is_sent(self):
        def no_network(*a, **k):
            raise AssertionError("network used")
        with mock.patch.object(socket, "create_connection", no_network), \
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
