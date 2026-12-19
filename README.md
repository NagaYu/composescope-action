# ComposeScope Action

> The ComposeScope Action, published in `NagaYu/composescope-action`. Its first published version is `v1.0.0`
> (major tag `v1`), which bundles the ComposeScope detector 0.4.0 of the public repository `NagaYu/composescope`.
> This README, `EULA.md` and `LICENSE-PAID-TERMS.md` have not been reviewed by a lawyer, and nothing here is legal
> advice.
>
> **The Polar organisation and benefit identifiers of this build are set** (`wrapper/licence_config.py`): a licence
> key given to the Action is verified with the licence service once per run (see "Data, the network and the cache").

ComposeScope reads your Compose files and tells you, before you run anything, where Docker Compose and podman-compose
would realise them differently. The answer for a file is *differs*, *no difference* or *cannot decide*. Every reported
difference names the line, what each tool will do there, and the evidence for that claim. It compares Docker Compose
5.8.1 with one pinned podman-compose release: 1.6.0 (default), 1.5.0 or 1.3.0 — the releases Linux distributions
actually ship. Deterministic and offline: the detector reads only your files.

The free Action checks every Compose file, gates CI and writes JSON. A licence (US$240 per GitHub account, 12 months,
no auto-renewal) adds a pull-request diff — did this pull request add a place where the two tools differ? — and
organisation-wide scans; SARIF and JUnit are included.

Disclosure: for podman-compose 1.3.0, 2.27% of files reported *no difference* do differ (4/176, Wilson 95%
0.89–5.70%), which does not meet the < 1% reference threshold. For 1.6.0 the accuracy thresholds were met at the point
estimate only (a conditional GO). *Cannot decide* is not a pass. Details: [How well it works](#how-well-it-works).

## Versions

| Part | Version | Where it shows |
|---|---|---|
| This Action | `v1.0.3` (major tag `v1`) | `uses: NagaYu/composescope-action@v1` |
| The bundled detector | `0.5.0` (from `v1.0.3`; `v1.0.0`–`v1.0.2` bundle `0.4.0`) | `tool.version` in every report |
| The engine packs | Docker Compose 5.8.1; podman-compose 1.6.0, 1.5.0, 1.3.0 (frozen) | `packs` (id and sha256) in every report |
| The public command line it matches | `NagaYu/composescope` commit `31d41ae` | `vendor/MANIFEST.json` |
| PyYAML (bundled) | `6.0.3`, pure Python | `THIRD_PARTY.md` |
| Compose Specification schema (bundled with the detector) | compose-go `v2.17.0`, Apache-2.0 | `THIRD_PARTY.md` |
| Python on the runner | `3.12` (`actions/setup-python`) | — |

## How well it works

These are the public repository's figures, unchanged; its README has the method and the denominators. Ground truth is
the engines themselves; the samples are public Compose files from GitHub, and the figures come from files that were
not used to write the rules they measure.

**podman-compose 1.6.0** — a pre-registered evaluation on a sealed sample of 444 files:

| | Threshold set in advance | Result |
|---|---|---|
| Same bytes on two runs | 100% | 444/444 |
| Files decided (not *cannot decide*) | reported only | 360/444 = 81.1% |
| Measured differences that a report explains | ≥ 80% | 60/63 = 95.2% |
| Reported differences that are real (file × class) | ≥ 90%, n ≥ 30 | 41/44 = 93.2% (Wilson 95%: 81.8–97.7%) |
| Files reported *no difference* that do differ | < 1% | 2/248 = 0.81% (Wilson 95%: 0.22–2.89%) |

The recorded outcome is **conditional GO**: every accuracy threshold was met at the point estimate, and one commercial
condition was not (a price anchor: no public price for a comparable cross-tool Compose audit has been found). Both
intervals still cross their thresholds, so the accuracy claim is a point estimate.

**podman-compose 1.5.0 and 1.3.0** — the same 444 files, measured once after the version rules were frozen (the
thresholds are the 1.6.0 ones, as a reference):

| | 1.5.0 | 1.3.0 |
|---|---|---|
| Files decided | 360/444 = 81.1% | 371/444 = 83.6% |
| Reported differences that are real (file × class) | 47/50 = 94.0% | 146/146 = 100% |
| Files reported *no difference* that do differ | 2/244 = 0.82% | **4/176 = 2.27% (Wilson 95%: 0.89–5.70%)** |

For 1.3.0 the miss rate **does not meet** the < 1% reference threshold. Any corrected figure would be measured after
the fact, so none is given.

**Detector 0.5.0, measured after the fact** (bundled from `v1.0.3`). 0.5.0 fixes the defects an adversarial fuzz audit
found. It was written after the figures above were known, so these figures are **not** a pre-registered result; the
tables above stay the evaluation of record. Same 444 files, same engine records; 3 files change per release:

| | 1.6.0 | 1.5.0 | 1.3.0 |
|---|---|---|---|
| Reported differences that are real (file × class) | 42/45 = 93.3% (Wilson 95%: 82.1–97.7%) | 48/51 = 94.1% | 147/147 = 100% |
| Files reported *no difference* that do differ | 1/247 = 0.40% (Wilson 95%: 0.07–2.26%) | 1/243 = 0.41% | 3/175 = 1.71% (Wilson 95%: 0.58–4.92%) |

For 1.3.0 the miss rate still **does not meet** the < 1% reference threshold. The public README lists the known gaps
of 0.5.0.

What these numbers do not show: precision per rule, behaviour on private Compose files, run-time effects, or results
on hosts other than the one measured (macOS arm64).

## What it answers

For each Compose file, the bundled detector (byte for byte the public command line, `vendor/MANIFEST.json`) compares
how the two pinned tools realise it and reports:

- **differs** — at least one difference, each with its line, YAML path, rule, what each tool does, the condition, and
  the evidence (`probe:` to `probe4:`, `src:`, `issue:`, `pack:`, `private-sample:` references; see the public README);
- **no difference** — no rule fired and nothing made the file undecidable. A statement about the rules ComposeScope
  has, not a guarantee;
- **cannot decide** — the result depends on something the file does not contain (an unset variable, a variable only
  one tool defines, another file pulled in by `include` or `extends`, `.env` lines the two tools may read
  differently). ComposeScope never reports such a file as *no difference*.

Systematic differences (the container-name separator, `-` versus `_`) are listed in the report but never make a file
*differ*.

ComposeScope runs nothing: no Docker, no podman, no containers. It reads the Compose file and the `.env` beside it
(unless `no-dotenv: true`); it does not read the runner's environment (declare variables with `env`). It does not say
which tool is right, and a reported difference is not a claim that either tool has a bug.

## Free and paid

| | Free | Paid |
|---|---|---|
| `mode` | `scan` only. `diff` and `org` run as a report-only scan (see "Modes") with a warning | `scan`, `diff`, `org` |
| What is checked | Every Compose file selected, every rule, any of the three podman-compose releases | The same |
| Report JSON | **Written** (`<out-dir>/reports/<n>.json`, one per file) | The same |
| Exit code | Fails on *differs* (see "Exit codes") | `scan`: the same. `diff`, `org`: their own gates |
| Job summary and annotations | Yes | Yes, plus the diff and organisation summaries |
| SARIF 2.1.0, JUnit XML | — | Included |
| Pull-request diff (`mode: diff`) | — | **Yes**: the differences this pull request adds, and the files it makes undecidable |
| Organisation-wide scan (`mode: org`) | — | **Yes** |

- **Commercial use of the free tier is allowed**: in repositories of companies and other organisations, and for
  commercial work (`EULA.md` §2).
- **You may gate on the free output**: failing a job or blocking a merge on the free exit code, the report JSON or
  the annotations is allowed (`EULA.md` §2).
- **Price**: US$240 per GitHub account for 12 months, a single payment that does not renew automatically
  (`LICENSE-PAID-TERMS.md` §5); refund within 14 days (§12). Licence keys are sold through Polar, the merchant of
  record. Buy a licence key: <https://buy.polar.sh/polar_cl_Sz2gzxPTYgcEl4IAnysmVV2ucRYoz9StSqVCm2dSrRz>.
- What you buy is the pull-request diff and the organisation-wide scan. SARIF and JUnit come with them and are not
  sold on their own. The price is set to test demand: no public price for a comparable cross-tool Compose audit has
  been found to anchor it.

## Quick start

Free, on every pull request and push (discovery finds the Compose files):

```yaml
name: composescope
on: [push, pull_request]
jobs:
  composescope:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<pinned commit>
      - uses: NagaYu/composescope-action@v1
        with:
          podman: '1.5.0'   # the release your servers have: 1.6.0 (default), 1.5.0 or 1.3.0
```

Several releases at once: use a matrix over `podman`.

Paid, pull-request diff (two checkouts side by side):

```yaml
on: pull_request
jobs:
  composescope-diff:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<pinned commit>
        with:
          ref: ${{ github.event.pull_request.base.sha }}
          path: base
      - uses: actions/checkout@<pinned commit>
        with:
          path: head
      - uses: NagaYu/composescope-action@v1
        with:
          mode: diff
          licence-key: ${{ secrets.COMPOSESCOPE_LICENCE_KEY }}
          base-path: base
          head-path: head
```

Paid, organisation-wide scan of repositories the workflow has already checked out:

```yaml
      - uses: NagaYu/composescope-action@v1
        with:
          mode: org
          licence-key: ${{ secrets.COMPOSESCOPE_LICENCE_KEY }}
          repos: |
            repos/api
            repos/deploy
```

Uploading the paid SARIF to code scanning has not been tested on GitHub's runners, so no upload step is documented
here.

## Which files are checked

ComposeScope checks one Compose file at a time. A file that pulls in another (`include`, `extends`) is *cannot
decide*; files are never merged.

**`files`**: one path per line, relative to the tree root, checked in the order written. Input errors of the Action
(nothing runs, exit 2): an absolute path, a `..` part, a backslash, a path listed twice. A listed file that does not
exist, is a symbolic link or resolves outside the tree is that file's input error.

**Discovery** (when `files` is empty): every file named exactly `compose.yaml`, `compose.yml`, `docker-compose.yaml`
or `docker-compose.yml`, anywhere in the tree, in path order. `.git` and `node_modules` are not entered; symbolic
links are not followed. Override files (`compose.override.yaml` and the like) and other names are not discovered:
list them in `files` (each is checked on its own).

**Limit**: at most 100 files per tree; the rest are listed in the summary as not checked.

## Modes

| `mode` | Free | Paid |
|---|---|---|
| `scan` (default) | The tree at `path` (default: the workspace) | The same, plus SARIF and JUnit |
| `diff` | A report-only scan of the head tree (`head-path`, else `path`) | The diff of `base-path` and `head-path` |
| `org` | A report-only scan of the working tree | Every repository in `repos` / `repos-file` |

A **report-only scan** writes the same reports, summary and annotations, but *differs* and *cannot decide* do not fail
the step (exit 0); input errors still do (exit 2).

### Pull-request diff (paid)

`base-path` and `head-path` are two checkouts side by side (nested or identical directories are an input error). Both
are scanned with the same options and files are paired by path. A difference counts as **new** when the head has it
and the base does not; it is identified by its rule, service, what it is about and what each tool does — not by its
line, so an edit above it does not make it new. The diff is written to `<out-dir>/composescope-diff.json`
(`composescope.diff/v1`), computed from the two sets of reports only.

| `fail-on` (diff) | Fails (exit 1) when |
|---|---|
| `new-difference` (default) | Any file has a new difference (an added file: all of its differences are new) |
| `none` | Never: report only |

`fail-on-cannot-decide: true` also fails when a file can no longer be decided. A head file's input error fails with 2
(`on-input-error: fail`); a base file's is a warning only. The head's SARIF results carry `baselineState` (`new` or
`unchanged`).

### Organisation-wide scan (paid)

The Action never clones or fetches: list the repositories your workflow has already checked out in `repos` (one per
line) and/or `repos-file` (a file in the workspace; blank lines and lines starting with `#` skipped). At most
`max-repos` (default 100) are scanned, in path order, each as in `mode: scan`. Entries that cannot be scanned are
recorded (`absolute-path`, `outside-workspace`, `not-a-directory`, `duplicate`, `no-file`, `over-max-repos`); nested
entries are an input error. The result is `<out-dir>/composescope-org.json` (`composescope.org-scan/v1`).
`fail-on: none` (default) reports only; `fail-on: differs` gives the scan's exit code over every file.

## Inputs

| Input | Tier | Default | Meaning |
|---|---|---|---|
| `mode` | both | `scan` | `scan` \| `diff` \| `org` |
| `licence-key` | both | empty | The licence key, from a secret. Empty = free tier. Not used on a pull request from a fork |
| `path` | both | empty (the workspace) | The tree to check, relative to the workspace |
| `files` | both | empty (discovery) | One Compose file per line (see "Which files are checked") |
| `podman` | both | `1.6.0` | `1.6.0` \| `1.5.0` \| `1.3.0` |
| `env` | both | empty | `KEY=VALUE` per line, passed as `--env`; others count as unset. Values can appear in the reports and the summary: do not pass secrets |
| `profiles` | both | empty | Active profiles, separated by spaces or new lines |
| `no-dotenv` | both | `false` | `true`: ignore the `.env` beside each file |
| `cannot-decide` | both | `warn` | `warn`: a file that cannot be decided passes with a warning. `fail`: exit 3 |
| `out-dir` | both | empty (`$RUNNER_TEMP/composescope-out`) | Where the reports and the paid files are written; relative to the workspace |
| `base-path` | paid | empty | `diff`: the base checkout (required) |
| `head-path` | both | empty (`path`) | `diff`: the head checkout |
| `repos` | paid | empty | `org`: the checked-out repositories, one path per line |
| `repos-file` | paid | empty | `org`: a file listing repository paths; pooled with `repos` |
| `max-repos` | paid | `100` | `org`: scan at most this many repositories |
| `fail-on` | paid | empty (`diff`: `new-difference`; `org`: `none`) | The gate of `diff` or `org` |
| `fail-on-cannot-decide` | paid | `false` | `diff`: `true` also fails when a file can no longer be decided |
| `on-licence-loss` | both | `free` | `free`: when the licence is lost, `scan` keeps its free exit code and `diff` / `org` become a report-only scan. `fail`: the step exits at least 1 |
| `on-input-error` | both | `fail` | `fail`: a file that cannot be read fails the step with 2. `warn`: a warning and 0 |
| `on-error` | both | `warn` | `warn`: an internal error is a warning and the step exits 0. `fail`: exit 2 |

Values are matched exactly. An invalid value of an input marked "both" is an input error in either tier (nothing is
checked, exit 2). Inputs marked "paid" are ignored by the free tier.

## Outputs

| Output | Tier | Value |
|---|---|---|
| `licence-state` | both | The licence state of this run (see "Licence states") |
| `exit-code` | both | The exit code of the step |
| `report-paths` | both | The paths of the report JSON files, one per line |
| `differs-count` | both | Files whose answer is *differs* |
| `undecidable-count` | both | Files whose answer is *cannot decide* |
| `finding-count` | both | Reported differences over all files (systematic ones not counted) |
| `sarif-path`, `junit-path` | paid | The SARIF and JUnit files |
| `diff-path` | paid | `diff`: `composescope-diff.json` |
| `org-path` | paid | `org`: `composescope-org.json` |
| `new-difference-count` | paid | `diff`: differences the head has and the base does not |
| `gate` | paid | `diff`, `org`: `pass` \| `fail` |

## Exit codes

`scan`, per file:

| The command line's answer | Action |
|---|---|
| *no difference* | `0` |
| *differs* | `1` |
| *cannot decide* | `cannot-decide: warn` (default): `0` and a warning. `fail`: `3` |
| input error (cannot be read; a listed file missing) | `on-input-error: fail` (default): `2`. `warn`: `0` and a warning |
| no report (internal error) | `on-error: warn` (default): `0` and a warning. `fail`: `2` |

The step returns the heaviest over all files, in the order **2 > 1 > 3 > 0**. Before any file is checked: an invalid
input, or bundled files that do not match `vendor/MANIFEST.json`, give **2** (the detector is not run).

> **What `cannot-decide: warn` lets through.** With the default, a file that cannot be decided passes with a warning.
> On the evaluation sample that was 16–19% of files. If such files must fail your CI, set `cannot-decide: fail`.

## Licence states

| `licence-state` | Tier | When |
|---|---|---|
| `FREE_NO_KEY` | free | `licence-key` is empty, or the run is for a pull request from a fork |
| `FREE_INVALID` | free | The licence service said the key is not valid |
| `FREE_EXPIRED` | free | The licence expired and its 14-day grace period has ended |
| `FREE_UNCONFIGURED` | free | This build of the Action has not been set up for sale: every run is free whatever key is given, and nothing is sent |
| `PAID_CACHED` | paid | A confirmation of the same key less than 24 hours old was found in the cache |
| `PAID_VERIFIED` | paid | The licence service confirmed the key on this run |
| `PAID_EXPIRY_GRACE` | paid | The licence expired less than 14 days ago |
| `PAID_UNVERIFIED` | paid | The licence service could not be reached (fail-open) |

Licences do not renew: buy a new key and replace the secret. The grace period and fail-open are courtesies and do not
extend the licence. A build not set up for sale never fails open.

## Data, the network and the cache

- **The detector** reads only the Compose files of your tree and the `.env` beside each. It makes no network request,
  reads no clock and does not read the process environment.
- **Without a licence key** (and on every run of a build that is not set up for sale) the Action's own code makes no
  network request and uses no cache. `actions/setup-python` may download Python onto the runner.
- **With a licence key**, once per run, the licence step sends one request (up to 3 attempts, 30 seconds in all) to
  `https://api.polar.sh/v1/customer-portal/license-keys/validate` with exactly three values: the key, the organisation
  id and the benefit id of this Action. No file name, report or repository name is sent.
- **The cache**: a record of the last answer is kept with `actions/cache` for 24 hours under a hash of the key; never
  the key.
- **Files on the runner**: the reports and the paid files stay in `out-dir` for later steps; the Action does not
  upload them.

## Files written

| Path (under `out-dir`) | Tier | Content |
|---|---|---|
| `reports/<n>.json` | both | The report of file `n` (in the order checked); in `diff`, the head tree's |
| `reports/index.json` | both | Which file each report is (`composescope.action-index/v1`) |
| `composescope.sarif`, `junit.xml` | paid | SARIF 2.1.0, JUnit XML |
| `reports/base/<n>.json` | paid | `diff`: the base tree's reports |
| `composescope-diff.json` | paid | `diff`: `composescope.diff/v1` |
| `reports/org/<i>/<n>.json` | paid | `org`: repository `i`, file `n` |
| `composescope-org.json` | paid | `org`: `composescope.org-scan/v1` |

Files of these names left by an earlier run are removed first; nothing else in `out-dir` is touched.

**`reports/<n>.json` is the same bytes as the public command line** run at the tree root on the same file:
`python3 -m composescope check <file> --format json --podman <P> [--env …] [--profile …] [--no-dotenv]`, whatever the
licence state. No licence information is ever written into a report.

## How the Action runs

- A composite Action. Python 3.12 is set up by `actions/setup-python` (pinned) without changing the job's
  environment; the wrapper uses the standard library only.
- Before anything else the bundle is checked against `vendor/MANIFEST.json`.
- The detector runs once per file in its own process, with the tree root as the working directory, started as
  `python -E -s -B -X utf8 -c <launcher>`: the bundled code is first on the import path and never the tree, so a
  `yaml.py` or `composescope/` in your repository is never imported, and no `.pyc` file is written.
- Runners it has been run on: GitHub's hosted `ubuntu-latest`, `windows-latest` and `macos-latest` (2026-12-18;
  Python 3.12.16 on Linux and 3.12.10 on Windows and macOS, as `actions/setup-python` installed them), in the free
  tier, with 14 cases (71 reports: the three podman-compose packs, discovery, non-ASCII names and values, CRLF and BOM
  files, *cannot decide* and an input error). On all three every report was byte-identical to the public command
  line's output for the same file, with the same exit codes and annotations. Locally: macOS (arm64), Python 3.13.
- Line endings on Windows: GitHub's Windows runners check out with `core.autocrlf=true`, so in a repository without a
  `.gitattributes` file the Compose and `.env` files arrive with CRLF line endings. The report is the public command
  line's output for the bytes on disk, and the only thing that changes from an LF checkout is the file's sha256 in the
  report (`input.sha256`); the verdict and the differences are the same.

## Limits

- ComposeScope compares how two pinned tools realise a file. It is not a run-time test, and *no difference* is not a
  statement that anything works.
- One file at a time; `include` and `extends` make a file *cannot decide*. `deploy.mode: global` replica counts are
  not modelled; YAML `!reset` / `!override` tags make a file *cannot decide*; one 1.3.0 rule
  (`K3.service_env_mount_reject`) also fires on long-syntax binds, where podman-compose 1.3.0 accepts the file;
  podman-compose 1.0.6, 1.1.0, 1.2.0 and 1.4.x have no pack (the public README's known gaps).
- For podman-compose 1.3.0 the measured miss rate does not meet the reference threshold; see above.
- The Action's code is public; the limits of the free tier are set by `EULA.md`, not by technical means.
- Contact for questions and reports: through the contact page at https://nagayu-portfolio.nagayu.workers.dev/en.

## Licences

- `EULA.md` — the terms for using the Action without a paid licence key (the free tier), including commercial use.
- `LICENSE-PAID-TERMS.md` — the terms of the paid licence.
- `THIRD_PARTY.md` — bundled and used third-party material (PyYAML, the Compose Specification schema, the GitHub
  Actions).
- `vendor/LICENSE` — a record copy of the public ComposeScope repository's licence. That licence permits evaluation
  only; running the detector inside this Action is permitted by `EULA.md` and `LICENSE-PAID-TERMS.md`, not by it.
