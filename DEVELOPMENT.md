# Developing the ComposeScope Action

> For the ComposeScope Action (`NagaYu/composescope-action`), first published version `v1.0.0`. These notes are for
> maintainers; users need `README.md`.

## Layout

| Path | What |
|---|---|
| `action.yml` | The composite Action: vendor check, licence (prep, cache restore, licence, cache save), scan, cleanup |
| `wrapper/` | The wrapper (standard library only): `selection.py` (which files), `launcher.py` (one CLI process per file), `scan.py` (exit codes), `render.py` (summary, annotations), `diff.py` (`composescope.diff/v1`), `org.py` (`composescope.org-scan/v1`), `sarif.py`, `junit.py`, `vendor_check.py`, `gh.py`, `__main__.py`; and the licence modules copied from the IsoCheck Action (`NagaYu/isocheck-action` `7818bc3`, each with its provenance paragraph): `licence.py`, `licence_state.py`, `licence_verify.py`, `polar.py`, `licence_config.py` |
| `vendor/` | The bundled detector (`composescope/`), PyYAML (`yaml/`), `LICENSE` (record copy) and `MANIFEST.json`. Rebuilt by `tools/build_vendor.py`, never edited by hand |
| `tools/build_vendor.py` | Rebuilds `vendor/` from the public repository's commit. Never run by the Action |
| `tests/` | `test_scan.py` (free scan: byte identity with the public CLI, selection, exit codes, planted modules), `test_licence.py` (the unset identifiers; the copied licence code against `polar_fake.py`), `test_paid.py` (SARIF, JUnit, diff, org), `test_vendor.py` (MANIFEST, tampering, rebuild), `test_docs.py` (the published wording, including the applicability sentences); `harness.py`, `polar_fake.py` (copied from the IsoCheck Action) |

## Commands

```
python3 -B -m unittest discover -s tests          # from this directory
python3 tools/build_vendor.py --public <clone of NagaYu/composescope> --yaml-from <IsoCheck Action vendor/yaml>
python3 -E -s -B -X utf8 -m wrapper.vendor_check vendor
```

`test_vendor.Rebuild` needs the two source directories; it looks for `../../ComposeScope-public` and
`../../isocheck-action/vendor/yaml` (or `COMPOSESCOPE_PUBLIC_CLONE` / `ISOCHECK_ACTION_YAML`) and is skipped without
them.

## Before sales start (conditions)

1. The owner creates ComposeScope's own Polar organisation, its License Keys benefit (12 months, no activation limit)
   and the product "ComposeScope CI Licence (12 months)" (one-time US$240, no automatic renewal).
2. The two UUIDs go into `wrapper/licence_config.py`; `tests/test_licence.py` `Unconfigured` is changed in the same
   commit, and a test against the fake server with the real identifiers is added.
3. The checkout link goes into `README.md` ("Free and paid"), replacing "Sales have not started; …", and the banner's
   "Licence keys are not on sale yet." is removed.
4. After the first purchase, the paid path of the published `@v1` is checked once with a real key (manual, as for
   FlagParity, RepoGrant and IsoCheck).
5. When the Action is listed on GitHub Marketplace, `README.md` ("Limits") and `EULA.md` §8 are changed in the same
   commit (the three earlier Actions had to fix this after listing).

## Releases

A release that changes only the wrapper or the documents is a new `v1.x.y` tag, and `v1` is moved to it. A new
detector version is bundled only after it is released in the public repository; `vendor/MANIFEST.json` records the
public commit.
