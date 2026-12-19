# Third-party material

> For the ComposeScope Action (`NagaYu/composescope-action`), first published version `v1.0.0`.

## Bundled in this repository

| Path | What | Version and source | Licence |
|---|---|---|---|
| `vendor/yaml/` | PyYAML, pure-Python modules only (17 `.py` files and its `LICENSE`, 18 files); no C extension (`_yaml`) is bundled, so `yaml.__with_libyaml__` is false. ComposeScope loads YAML with `yaml.SafeLoader` explicitly | 6.0.3; the same 18 files, byte for byte, as the IsoCheck Action's bundle (`NagaYu/isocheck-action`, `vendor/yaml/`), whose sha256 are recorded in `tools/build_vendor.py` | MIT. Full text in `vendor/yaml/LICENSE` (sha256 `8d3928f9dc4490fd635707cb88eb26bd764102a7282954307d3e5167a577e8a4`): "Copyright (c) 2017-2021 Ingy döt Net", "Copyright (c) 2006-2016 Kirill Simonov" |
| `vendor/composescope/` | The ComposeScope detector 0.5.0, its four engine packs and its value-check table (17 files with the schema below; `v1.0.0`–`v1.0.2` bundled 0.4.0, 12 files) | The `composescope/` tree `4218fcc6` of `NagaYu/composescope` commit `31d41ae0` | Not third-party: proprietary, all rights reserved (`vendor/LICENSE`). Inside this Action it is used under `EULA.md` (free tier) and `LICENSE-PAID-TERMS.md` (paid tier) |
| `vendor/composescope/spec/compose-spec.v2.17.0.json` | The Compose Specification JSON schema, used by the detector to emulate Docker Compose's own value checks | compose-go `v2.17.0`, `schema/compose-spec.json` (sha256 `49eb9a1e1de41315949f302f8e6221bb42acd6038977f7c0974e38596ec4cdf6`), as bundled in `NagaYu/composescope` | Apache License 2.0. Full text in `vendor/composescope/spec/LICENSE` and compose-go's `NOTICE` in `vendor/composescope/spec/NOTICE` (both byte for byte from compose-go `v2.17.0`): "The Compose Specification", "Copyright 2020 The Compose Specification Authors". Not covered by `vendor/LICENSE`, `EULA.md` or `LICENSE-PAID-TERMS.md` |
| `vendor/LICENSE` | A record copy of the public repository's `LICENSE` | `NagaYu/composescope` commit `31d41ae0`, git blob `6411a09a` | — |

`vendor/MANIFEST.json` lists the git blob, sha256 and size of every bundled file and where each came from. The
Action checks the bundle against it before every run and does not run the detector when anything differs.

## Used, not bundled

These Actions are fetched by the GitHub runner at the pinned commits when the Action runs. They are not copied into
this repository.

| Action | Pinned commit | Licence |
|---|---|---|
| `actions/setup-python` v7.1.0 | `6d4fd22b20465ccc0f7354476588e8df7c9ca0e0` | MIT (not re-read for this Action: the same pin as the IsoCheck Action, whose `THIRD_PARTY.md` records it) |
| `actions/cache/restore`, `actions/cache/save` v6.1.0 | `55cc8345863c7cc4c66a329aec7e433d2d1c52a9` | MIT (likewise) |
