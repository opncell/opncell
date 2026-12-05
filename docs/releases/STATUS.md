# Release status

Revision **26.7.2_55** is built and staged for public promotion. Revision **26.7.2_54** remains public and was installed successfully on .52, .55 and .56. See [revision 55](26.7.2_55.md).

## Historical release checkpoints

# Release status

Revision 54: [slice SD schema correction](26.7.2_54.md), built and staged for promotion; tag `release-26.7.2_54`.

- **Latest frozen test package: 26.7.2_53**. Source and port recipe frozen under `release-26.7.2_53`; a single-package upgrade archive is prepared. One appliance upgrade, package integrity, retained process IDs and subscriber/key/configuration preservation passed. Deployment-specific YAML editor, help, completion and presentation were checked in Safari. 115 Python tests, 3 PHP topology/MongoDB lifecycle fixtures and completion tests passed. Live UE-pool changes, fresh installs and reboot acceptance remain outstanding for these additions. Public activation is separate. See [revision 53](26.7.2_53.md).

- **Current public release: 26.7.2_32**, activated 2026-11-11. Three appliance repository upgrades passed. The built-in firmware package action upgraded revision 31 to 32; a subsequent OPNsense 26.7.9 upgrade/reboot retained working 5G SA services, MongoDB access and Hnet configuration. Package integrity, 89 automated tests and 116 staged HTTP file hashes passed. Revision 27 is retained for rollback and the FreeBSD 14 route is preserved. See [release 32](26.7.2_32.md).

The entries below are historical checkpoints; their pending status describes that checkpoint, not the current release.

- 26.7.2_26: OPNcell-c acceptance confirmed for fast subscriber edits, integral policy display and successful saves.
- 26.7.2_27: frozen under Git tag release-26.7.2_27. Three existing FreeBSD 15 installations upgraded successfully directly from the versioned HTTP repository. Backend checks passed for data consistency, editing, export, active diagnostics, package integrity and boot settings. Host-specific evidence remains private. Public staging passed 117 HTTP hash checks and both CPU-route preflights. Live activation, GUI spacing confirmation and reboot testing remain separate. Changes after the freeze require a new revision.


- 26.7.2_16: installed and tested on OPNcell-c. Diagnostics layout, hourly filter and Clear were confirmed; Download appears to work. Hourly log rotation still requires verification.
- 26.7.2_19: private Diagnostics candidate with running-daemon list, independent All row/timeframe selectors and CPU-info messaging; appliance acceptance pending.
- 26.7.2_18: public dual CPU catalogs activated on 2026-11-09. HTTP checks and stable-URL CPU preflights passed; full installer acceptance remains pending. See 26.7.2_18.md.
- 26.7.2_17 AVX test candidate (superseded by 18): private catalog only. The official precompiled MongoDB artifact passed isolated database/index/restart tests on the AVX2 repo host; the packaged CPU-selection preflight also passed. Full OPNsense installation/migration testing remains outstanding.
- Public repository activation is separate from these source commits. This branch does not switch live package repositories.
- Profile Subscribed users count sorting remains outstanding.

The portable MongoDB 8.0.34_3 build and the official AVX-capable 8.0.34_1 artifact use separate catalogs. Do not mix them. Consult 26.7.2_17-avx-test.md for the exact-checksum exception to the official package's incorrect NOAVX metadata.

stage-public-repository.py now stages a new dual CPU release without activating it. It verifies HTTP hashes and preserves the working FreeBSD 14 route before any live-link change.
