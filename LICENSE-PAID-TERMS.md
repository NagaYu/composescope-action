# ComposeScope Action — Paid Licence Terms

> These terms apply to licence keys for the ComposeScope Action published in `NagaYu/composescope-action`, from its
> first published version, `v1.0.0`.
>
> These terms have not been reviewed by a lawyer, and nothing in them is legal advice.

Terms version: 2, published with the ComposeScope Action `v1.0.3` (version 1 was published with `v1.0.0`).

## 1. Parties, acceptance and definitions

1.1 The parties are ComposeScope's copyright holder ("we") and the person or organisation that buys a licence key
("you"). You accept these terms when you buy a licence key at checkout. The checkout is run by a merchant of record
(Polar), which sells the key to you on our behalf.

1.2 In these terms:

- **"The Action"** is the ComposeScope GitHub Action, version 1.x (`NagaYu/composescope-action`).
- **"The bundled detector"** is the ComposeScope detector bundled in the Action (`vendor/composescope/`), version
  0.4.x (Action `v1.0.0` to `v1.0.2`) or 0.5.x (from `v1.0.3`), with its engine packs, as identified by the commit and the file hashes recorded in `vendor/MANIFEST.json`.
- **"The engine packs"** are the four frozen packs the bundled detector uses: Docker Compose 5.8.1 (sha256
  `163785e9ea031e08bda49c925b01edde67967261d2dcdd51e6bfa2581aae7cc6`) and podman-compose 1.6.0 (`9ecaf0ef313351bd9c3486ed2adafdc78941b1dbf94612fd4a1183646c7ecaec`),
  1.5.0 (`ea7b68e2020a58570b06880a31ba23bba99d54b3fb9a60c71e62c3720ae41934`) and 1.3.0
  (`a0998b400b7b3a29a8df3f06cb25eb0113738425eaef4b7ba44134241a918797`).
- **"Licence key"** is the key you receive on purchase, valid for the Action's licence-service organisation and
  benefit (as set in the Action's `wrapper/licence_config.py`; product "ComposeScope CI Licence (12 months)").
- **"The account"** is the one GitHub account (a user or an organisation) the licence is for.
- **"Paid features"** are the pull-request diff (`mode: diff`), the organisation-wide scan (`mode: org`), and SARIF
  2.1.0 and JUnit XML output, as described in `README.md`.

## 2. Licence grant

For the term (§5), we grant you a non-exclusive, non-transferable licence to run the Action, unmodified, with the
licence key, in GitHub Actions workflows of the account's repositories, with the paid features on, including for
commercial purposes. The bundled detector may be run only by the Action. Everything `EULA.md` allows in the free tier
stays allowed.

## 3. What the reports cover

3.1 The reports of the Action 1.x are reports of **the bundled detector (0.4.x or 0.5.x, §1.2) with the engine
packs**. Each report
names the two packs it used and their sha256.

3.2 One pair is compared per run: Docker Compose 5.8.1 with one of podman-compose 1.6.0, 1.5.0 or 1.3.0. Other
releases of either tool are not covered. Packs are frozen; we do not promise to build packs for later releases.

3.3 The comparison is of how the two tools realise the Compose file (the Compose model, and the `podman run`
arguments podman-compose builds). What podman then does with those arguments, and anything that appears only at run
time, is out of scope.

3.4 A licence covers the version of the Action you run within the term. A later Action that bundles a different
detector minor version or different packs may come with changed terms (§16).

## 4. What a report means

A report is a computation from your Compose file, the `.env` beside it (unless `no-dotenv` is set) and the variables
you declare. *Differs* is not a claim that either tool has a bug. *No difference* means that no rule fired and nothing
made the file undecidable; it is not a guarantee. *Cannot decide* is its own answer, not a pass.

## 5. The licence unit and the term

5.1 One licence key is for **one GitHub account** and its repositories, for **12 months** from purchase. The price is
US$240, paid once. **The licence does not renew automatically**: to continue, buy a new licence key.

5.2 The 30-day expiry notice, the 14-day grace period after expiry, the 24-hour cache and the paid behaviour when the
licence service cannot be reached (fail-open) are courtesies of the implementation. They do not extend the term and
may change in later versions.

5.3 The organisation-wide scan may be run only on repositories of the account.

5.4 Auditing a third party's Compose files (a one-off audit with a human-written report) is not part of this licence;
it is offered, if at all, under a separate contract.

## 6. Restrictions

You may not: share the licence key with, or use it for, another account; circumvent or change the licence check, its
cache records or the Action in order to turn paid features on; run the bundled detector outside the Action, or use
the public ComposeScope command line in production; copy the bundled detector or the engine packs out of the Action
or redistribute them; remove copyright, licence or attribution notices.

## 7. Fixes and the measured record

7.1 You may report wrong and missed differences. We decide whether and when to fix them; no fix and no time for one
is promised.

7.2 A fix to the detector is first released in the public ComposeScope repository, and only then bundled into a new
version of the Action.

7.3 **The measured record.** For podman-compose 1.6.0, a pre-registered evaluation on 444 files not used to write the
rules recorded a **conditional GO**: every accuracy threshold was met at the point estimate (for example, files
reported *no difference* that do differ: 2/248 = 0.81%, Wilson 95% 0.22–2.89%, against < 1%), and the intervals cross
the thresholds. For podman-compose 1.3.0 that rate is **4/176 = 2.27% (Wilson 95% 0.89–5.70%), which does not meet the
< 1% reference threshold**. On that sample 16–19% of files get *cannot decide*. `README.md` ("How well it works") has
the full record with denominators.

## 8. Security vulnerabilities

The Action reads Compose files that may come from untrusted sources (for example pull requests). A parser fault in
the bundled detector or the wrapper — an uncaught exception, excessive use of memory or time, or reading outside the
tree — is treated as a vulnerability. Report vulnerabilities through the contact in `EULA.md` §9. No response time is
promised.

## 9. Data

9.1 With a licence key, once per run, the Action sends the licence key, the Action's organisation id and its benefit
id to the merchant of record's licence-validation service. Nothing else is sent: no repository name, file name, file
content or report.

9.2 The Action keeps a record of the last answer in the workflow's cache for 24 hours, under a hash of the key; the
key itself is not stored. The job summary shows the licence state and the expiry date.

9.3 What the merchant of record itself records about each validation is governed by its own terms and privacy
notice; we have not checked it for these terms.

## 10. No warranty

THE ACTION, THE BUNDLED DETECTOR AND THE ENGINE PACKS ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING ANY WARRANTY OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE OR NON-INFRINGEMENT. A report is
a computation from your files and the engine packs (§4); it can be wrong or incomplete.

## 11. Limitation of liability

TO THE EXTENT THE LAW ALLOWS, OUR TOTAL LIABILITY ARISING FROM OR IN CONNECTION WITH THE LICENCE, THE ACTION OR ITS
OUTPUT IS LIMITED TO THE AMOUNT YOU PAID FOR THE LICENCE KEY CONCERNED, AND WE ARE NOT LIABLE FOR INDIRECT OR
CONSEQUENTIAL LOSS, INCLUDING LOSS ARISING FROM A DECISION TO PASS OR FAIL A BUILD ON THE ACTION'S OUTPUT.

## 12. Refunds

Within **14 days** of purchase you may ask for a full refund, for any reason. When the refund is made, the licence
key is revoked, and the Action then runs in the free tier with it. How a refund is requested through the merchant
of record, and the revocation of the key on a refund, have not been tested.

## 13. Termination

We may end the licence, without refund, if you break §6 — in particular by circumventing the licence check, sharing
the licence key with another account, or running the bundled detector or the public command line in production
outside the Action. When the licence ends, the paid features stop and `EULA.md` alone applies.

## 14. Third-party material

PyYAML 6.0.3 is bundled under its MIT licence (`THIRD_PARTY.md`, `vendor/yaml/LICENSE`). From `v1.0.3`, the Compose
Specification schema (`vendor/composescope/spec/compose-spec.v2.17.0.json`, from compose-go v2.17.0) is bundled under
the Apache License 2.0 (`THIRD_PARTY.md`, `vendor/composescope/spec/LICENSE` and `NOTICE`). These terms do not restrict
what those licences allow.

## 15. Governing law and venue

These terms are governed by the laws of Japan.

## 16. Changes; entire agreement

We may publish new versions of these terms for later versions of the Action; a licence key bought under one version
of the terms keeps that version for its term. These terms, `EULA.md` and the merchant of record's purchase terms are
the whole agreement about the paid licence.
