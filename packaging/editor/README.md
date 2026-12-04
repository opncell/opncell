# YAML editor build

The candidate uses CodeMirror 6 with YAML syntax highlighting and a shared backend schema. Assets are bundled locally; appliances need neither Node/npm nor a CDN connection. Only compiled JavaScript and bundled dependency licenses are shipped.

Rebuild from this directory:

```sh
npm ci --ignore-scripts
npm test
npm run build
```

Versions and transitive dependencies are pinned in `package-lock.json`. `build.mjs` records licenses for all packages included in the bundle. Build dependencies are not runtime package dependencies.

The Open5GS 2.8.0 schema is at `opncell/src/opnsense/scripts/opncell/open5gs-overrides.schema.json`. Regenerate it from the repository root with `python3 packaging/scripts/generate-override-schema.py` (PyYAML required). It derives known fields from the packaged defaults and adds reviewed constraints and descriptions. This is partial coverage, not a complete upstream schema.

Both validation and completion use that same artifact. The editor fetches it from the authenticated `yamlSchema` API. Debounced lint requests go to `validateYaml`, which uses the same Python validator invoked during backend Apply. Syntax errors and invalid known values block Apply. Unknown options remain editable and appear as warnings in the editor and final preview.
