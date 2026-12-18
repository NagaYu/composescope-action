"""The merchant-of-record constants the Action is built with.

ComposeScope provenance: copied from the IsoCheck Action, `NagaYu/isocheck-action` `7818bc348cb1` (the same blob at
the live `main`, `aba7af4`), file sha256 fb605a025f89cc7c2578a57a27be5eaf0ef8a80b2f8947180cc3a698988f82dc, itself
copied from RepoGrant and FlagParity. Adapted for ComposeScope: this docstring, and the two identifiers. The code is
otherwise IsoCheck's.

This module is the only place the verification endpoint and the public Polar identifiers are set. They are constants
of the build: no Action input and no environment variable changes them. The only endpoint wired in is Polar
production.

ORGANIZATION_ID and BENEFIT_ID are ComposeScope's own in Polar production (an organisation separate from FlagParity's,
RepoGrant's and IsoCheck's; the benefit_id is always sent): the organisation "ComposeScope" and its License Keys
benefit (12 months, no activation limit), made by the owner and set here from v1.0.1. They are public identifiers, not
secrets: they ship inside the public Action.

If either were unset (None) or not a UUID, wrapper.licence.run would give FREE_UNCONFIGURED for any key, with or
without one, and send nothing: fail-open is a courtesy to a configured Action that cannot reach Polar, not to an Action
that has not been set up for sale (IsoCheck §9.1, which this build inherits). The tests keep that state by setting the
identifiers to None in memory (tests/test_licence.py, Unconfigured).

The local tests use test identifiers and point an adapter at a fake server on 127.0.0.1 (tests/polar_fake.py); they
never change this file and never send a request to Polar.
"""
from . import polar

PROVIDER = polar.PROVIDER
BASE_URL = polar.PRODUCTION
ORGANIZATION_ID = "0678842d-a066-46a8-a821-dbb478c11ab5"  # ComposeScope's own Polar organisation
BENEFIT_ID = "aa07b299-6535-44cb-be76-7dd5b370599e"       # ComposeScope's License Keys benefit (12 months)


def adapter():
    return polar.PolarAdapter(BASE_URL)


def provider_ref():
    return {"organization_id": ORGANIZATION_ID, "benefit_id": BENEFIT_ID}
