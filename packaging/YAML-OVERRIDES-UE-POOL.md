# Persistent YAML overrides and the default UE pool (revision 33 candidate)

The Network form adds an IPv4 UE address pool and an advanced YAML overrides editor. Both are stored under the cellular general model in OPNsense configuration backups. This is candidate source; appliance and GUI acceptance are required before publishing a package.

## UE pool

For example, `10.46.0.0/16` selects the default IPv4 allocation network in both SMF and UPF. The first host, `10.46.0.1`, becomes their session gateway and the saved EPC interface address with a `/32` mask. UPF startup configures the live epc0 endpoint and adds the UE pool route through epc0. The allocation network remains `/16`; it is not reduced to `/32`.

The editor initially reads the existing UPF IPv4 pool, rather than replacing an existing deployment with a default. A blank saved value preserves unmanaged pool settings. Only one IPv4 session per SMF/UPF is supported by this control; multiple DNN-specific IPv4 pools and explicit allocation ranges are rejected rather than silently rewritten. IPv6 sessions are retained.

Validation rejects noncanonical networks, unusable IPv4 ranges and overlaps with other configured/live interfaces, virtual IPs and saved static routes. An EPC assignment to epc0 is required. This does not rewrite NAT/firewall rules, static subscriber addresses, external router routes or eSIM/subscriber provisioning: review those references when changing the pool.

## YAML overrides

The editor is a YAML mapping from daemon name to its configuration patch:

```yaml
smf:
  smf:
    mtu: 1400
    dns: [1.1.1.1, 9.9.9.9]
amf:
  amf:
    network_name:
      short: MyCore
```

Mappings merge recursively; lists replace in full; a null mapping value deletes that key. Removing an override restores its prior value while retaining unrelated manual edits. If an externally edited setting conflicts with an earlier override, Apply refuses to overwrite it. Use Hnet management for Hnet references and the UE pool control for managed SMF/UPF session networks.

Overrides are applied after managed topology fields. YAML aliases, duplicate keys, unsupported types, unknown daemon names and oversized/deeply nested documents are rejected. This validates document structure, not every Open5GS-specific option. Service startup verification detects runtime failures; unknown options may still require administrator review. YAML serialization does not retain comments or formatting.

## Preview, recovery and persistence

Apply validates a draft, displays the proposed YAML and EPC endpoint changes, and requires confirmation before restarting cellular services. A preview token detects changed configuration before writing. Override requests travel through private temporary files rather than command arguments. MongoDB is left running when healthy.

The backend retains private YAML/overlay recovery snapshots under `/var/db/opncell/yaml-overrides/`. If applying a topology fails, it restores YAML, the EPC endpoint and previous topology settings and attempts to restart the prior topology. Recovery failure is reported explicitly. Configuration backups retain override intent; local recovery snapshots are separate and should also be secured by administrators.

Changing the UE pool interrupts active data sessions. Initial appliance testing must use an isolated test core, confirm routing and mask after restart/reboot, and exercise failure recovery before public release.

## Revision 34 candidate: editor assistance

The editor adds YAML highlighting, two-space indentation, line numbers, Ctrl-Space completion and a Suggest fields button. Suggestions and field help come from the packaged Open5GS 2.8.0 schema. Known types, ranges and severity names are validated on the backend for both lint requests and Apply; unsupported fields warn without being discarded. Mapping null values continue to mean deletion; null list entries are rejected. Inline validation displays source locations, and the final preview repeats warnings. If linting cannot connect, the editor reports that condition and Apply still performs backend checks.

The schema covers known fields from packaged defaults plus reviewed constraints. It does not claim exhaustive coverage of every upstream option. The CodeMirror bundle is served locally, with pinned build dependencies and retained licenses; Node/npm are not installed on appliances. See `packaging/editor/README.md` for reproducible builds.

Revision 35 replaces the blank override form with a full-width editor containing
current YAML for running Open5GS daemons. Sections fold, Ctrl-F searches, and Reset
edits restores the loaded text. The backend converts edits to persistent merge
patches, preserves inactive-daemon overrides, and refuses stale configurations or
removal of whole daemon sections. Hnet references are visible, but edits must use
the Hnet page. Existing preview and transaction rollback remain in use. The editor
normalizes YAML formatting; comments from source files are not displayed.

Revision 37 adds Command-Shift-Space completion on macOS and platform-specific
shortcut hints. Revision 38 displays every lint error/warning below the editor,
including its line and field path; each item opens the corresponding source line.

Revision 39 puts editor guidance behind an accessible help button. It also fixes
legacy renderer placement of logging severity: Open5GS 2.8.0 consumes logger.level,
while logger.file only consumes path/timestamp (lib/app/ogs-init.c). Rendering no
longer forces debug severity. Legacy nested severity moves to logger.level only
when no explicit root severity exists; explicit root values take precedence.
Validation rejects the ignored nested setting with a targeted correction message.

Revision 49 selects editor documents from the chosen deployment, using the same
NETWORKS definitions as boot verification, instead of querying running processes.
4G/NSA loads nine Open5GS files, SA eleven, and UPF only upf.yaml. Missing required
files are reported rather than silently omitted. Snapshot tokens include topology;
conversion rejects sections outside that deployment. Switching selections keeps
per-deployment unsaved drafts, including their original text for Reset edits, and
ignores responses from superseded loads. Selection alone does not apply changes.
Editor help now uses the same div/small markup as the standard form help text.
