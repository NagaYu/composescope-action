"""The merchant-of-record constants the Action is built with.

ComposeScope provenance: copied from the IsoCheck Action, `NagaYu/isocheck-action` `7818bc348cb1` (the same blob at
the live `main`, `aba7af4`), file sha256 fb605a025f89cc7c2578a57a27be5eaf0ef8a80b2f8947180cc3a698988f82dc, itself
copied from RepoGrant and FlagParity. Adapted for ComposeScope: this docstring, and the two identifiers, which are
UNSET (None) in this build. The code is otherwise IsoCheck's.

This module is the only place the verification endpoint and the public Polar identifiers are set. They are constants
of the build: no Action input and no environment variable changes them. The only endpoint wired in is Polar
production.

ORGANIZATION_ID and BENEFIT_ID are UNSET: no Polar organisation, benefit or product exists for ComposeScope yet.
While they are unset, wrapper.licence.run gives FREE_UNCONFIGURED for any key, with or without one, and sends nothing:
fail-open is a courtesy to a configured Action that cannot reach Polar, not to an Action that has not been set up for
sale (IsoCheck §9.1, which this build inherits).

When the owner has created ComposeScope's own Polar organisation and its License Keys benefit (12 months, no
activation), the two UUIDs go here, and the tests that pin the unset state are updated in the same change
(tests/test_licence.py, Unconfigured). They are public identifiers, not secrets: they ship inside the public Action.

The local tests use test identifiers and point an adapter at a fake server on 127.0.0.1 (tests/polar_fake.py); they
never change this file and never send a request to Polar.
"""
from . import polar

PROVIDER = polar.PROVIDER
BASE_URL = polar.PRODUCTION
ORGANIZATION_ID = None   # UNSET: ComposeScope's own Polar organisation (not created; owner approval item)
BENEFIT_ID = None        # UNSET: ComposeScope's License Keys benefit (not created; owner approval item)


def adapter():
    return polar.PolarAdapter(BASE_URL)


def provider_ref():
    return {"organization_id": ORGANIZATION_ID, "benefit_id": BENEFIT_ID}
