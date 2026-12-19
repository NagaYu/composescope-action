# ComposeScope Action — Free Use Licence

> This licence applies to the ComposeScope Action published in `NagaYu/composescope-action`, from its first
> published version, `v1.0.0`.
>
> The public ComposeScope repository's `LICENSE` (a record copy is in `vendor/LICENSE`) permits evaluation only and
> forbids production and commercial use without the copyright holder's prior written permission. **This document is
> the whole of the permission to run the Action, and the detector bundled in it, without a paid licence key.** It
> does not change the public repository's `LICENSE`.
>
> This licence has not been reviewed by a lawyer, and nothing in it is legal advice.

Copyright (c) 2026 NagaYu. All rights reserved.

## 1. What this licence is for

This licence applies when you use the ComposeScope GitHub Action (`NagaYu/composescope-action`, here "the Action")
without a valid paid licence key ("the free tier"). The Action includes:

- the ComposeScope detector and its engine packs, bundled in `vendor/composescope/` ("the bundled detector");
- PyYAML, bundled in `vendor/yaml/`, which is third-party software under its own MIT licence (`THIRD_PARTY.md`); this
  licence does not restrict what PyYAML's licence allows;
- the Compose Specification schema, bundled with the detector in `vendor/composescope/spec/`
  (`compose-spec.v2.17.0.json`, from compose-go v2.17.0), which is third-party material under the Apache License 2.0
  (`THIRD_PARTY.md`, `vendor/composescope/spec/LICENSE` and `NOTICE`); this licence does not restrict what that
  licence allows.

Use with a valid paid licence key is governed by `LICENSE-PAID-TERMS.md`.

## 2. What you may do

1. You may run the Action, unmodified, as a step of GitHub Actions workflows in any repository, free of charge.
2. **Commercial use is included.** You may use the free tier in repositories owned by companies and other
   organisations, in private repositories and for commercial work.
3. **You may gate on the free tier's output.** You may let the Action's exit code fail a job, block a merge or stop a
   deployment, and you may read the report JSON files, the annotations, the job summary and the step outputs with
   other tools, keep them and act on them.
4. The bundled detector may be run only by the Action itself, as part of a run of the Action. This licence does not
   permit starting the bundled detector, or any copy of it, in any other way.

## 3. What you may not do

- Turn on a paid feature (`mode: diff`, `mode: org`, SARIF, JUnit) without a valid paid licence key, for example by
  changing the Action, its licence check, its configuration or its cache records, or by running a changed copy.
- Run the bundled detector outside the Action, or use the public ComposeScope command line
  (`python3 -m composescope`) in production, in your own workflows or for commercial purposes. Outside the Action the
  public repository's `LICENSE` applies, and it permits evaluation only.
- Copy the bundled detector or its engine packs out of the Action, or redistribute the Action, the bundled detector
  or a changed version of them, beyond what GitHub's own features for public repositories do.
- Remove or change copyright, licence or attribution notices, including `vendor/LICENSE` and the notices in
  `THIRD_PARTY.md`.

The Action's code is public and these limits are not enforced by technical means; they are conditions of this
licence.

## 4. Ownership

This is a licence to use, not a sale. The Action, the bundled detector, its engine packs and the documents in this
repository remain the copyright holder's; no ownership or other right passes to you except the permission in §2.
Every right not expressly granted is reserved.

## 5. Data

- In the free tier the Action's own code sends nothing anywhere: it makes no network request and uses no cache. It
  works on the directory tree given by `path` (by default the workspace): the bundled detector reads the Compose
  files there and the `.env` beside each (and itself makes no network request, reads no clock and does not read the
  process environment), and the Action writes the report JSON files to `out-dir` on the runner, the job summary, the
  annotations and the step outputs, and removes its working directory at the end of the step. (Installing Python
  3.12 on the runner is done by `actions/setup-python`, which may fetch it over the network.)
- If a licence key is given, the Action's licence step sends exactly three values — the key, the Action's
  organisation id and its benefit id — to the licence service (Polar), once per run, and keeps a record of the answer
  in the workflow's cache under a hash of the key (never the key). Nothing about your repository is sent. Details:
  `README.md` ("Data, the network and the cache") and `LICENSE-PAID-TERMS.md` §9.
- A build of the Action whose licence-service identifiers are not set sends nothing, even when a key is given.

## 6. No warranty; limitation of liability

THE ACTION AND THE BUNDLED DETECTOR ARE PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING
ANY WARRANTY OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE OR NON-INFRINGEMENT.

**What a report is.** A report compares how two pinned tools — Docker Compose 5.8.1 and one pinned podman-compose
release — realise your Compose file, from the file (and the `.env` beside it) alone, using the bundled engine packs.
It does not run anything and says nothing about what happens at run time. *Differs* is not a claim that either tool
has a bug. *No difference* means that no rule fired and nothing made the file undecidable; it is not a guarantee.
*Cannot decide* is its own answer, not a pass. Reports can be wrong or incomplete.

**The measured record.** For podman-compose 1.6.0 the pre-registered evaluation's recorded outcome is conditional GO:
every accuracy threshold was met at the point estimate, and the confidence intervals cross the thresholds. For
podman-compose 1.3.0 the rate of files reported *no difference* that do differ is 4/176 = 2.27%, which does not meet
the < 1% reference threshold. The figures and their denominators are in `README.md` ("How well it works").

TO THE EXTENT THE LAW ALLOWS, THE COPYRIGHT HOLDER IS NOT LIABLE FOR ANY CLAIM, DAMAGE OR OTHER LIABILITY ARISING FROM
OR IN CONNECTION WITH THE ACTION, ITS OUTPUT OR ITS USE, INCLUDING A DECISION TO PASS OR FAIL A BUILD ON ITS OUTPUT.

## 7. When this licence ends

This licence ends automatically, without notice, if you do anything §3 does not allow. When it ends you must stop
using the Action. Later versions of the Action may be offered on other terms, or without a free tier.

## 8. GitHub Marketplace

The Action is listed on GitHub Marketplace.

## 9. Contact

Questions and reports: through the contact page at https://nagayu-portfolio.nagayu.workers.dev/en.
