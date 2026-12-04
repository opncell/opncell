// Schema-driven completion, shared by the editor and Node regression tests.
import {parser} from '@lezer/yaml';
export function resolve(schema, spec) {
  while (spec && spec.$ref) {
    spec = spec.$ref.slice(2).split('/').reduce((node, key) => node[key], schema);
  }
  return spec || {};
}
export function contextAt(text, position) {
  const lineStart = text.lastIndexOf('\n', position - 1) + 1;
  const prefix = text.slice(lineStart, position);
  const blank = /^\s*(?:-\s*)?$/.test(prefix);
  let parsed = text;
  let anchor = position;
  if (blank || /[,\{]\s*$/.test(prefix)) {
    parsed = text.slice(0, position) + '__opncell_cursor__: null' + text.slice(position);
    anchor = position + 1;
  } else if (/:\s*$/.test(prefix)) {
    parsed = text.slice(0, position) + 'null' + text.slice(position);
    anchor = position + 1;
  } else if (/^\s*(?:-\s*)?[A-Za-z_][A-Za-z0-9_-]*$/.test(prefix)) {
    parsed = text.slice(0, position) + ': null' + text.slice(position);
  }
  const indent = prefix.match(/^ */)[0].length;
  let node = parser.parse(parsed).resolveInner(anchor, -1);
  const ancestry = [];
  for (; node; node = node.parent) ancestry.unshift(node);
  const path = [];
  let value = false;
  const nearestPair = ancestry.filter(n => n.name === 'Pair').at(-1);
  for (const ancestor of ancestry) {
    if (ancestor.name === 'Item') { path.push(0); continue; }
    if (ancestor.name !== 'Pair') continue;
    const key = ancestor.getChild('Key');
    const colon = ancestor.getChild(':');
    if (!key || !colon || colon.to > position) continue;
    const keyLine = text.lastIndexOf('\n', key.from - 1) + 1;
    if (blank && key.from - keyLine >= indent) continue;
    path.push(text.slice(key.from, key.to).replace(/^(['"])(.*)\1$/, '$2'));
    if (ancestor === nearestPair) value = !blank && keyLine === lineStart;
  }
  return {path, value};
}
export function optionsAt(schema, text, position) {
  const context = contextAt(text, position);
  let spec = schema;
  for (const key of context.path) {
    spec = resolve(schema, spec);
    spec = typeof key === 'number' ? spec.items : spec.properties?.[key];
    if (!spec) return [];
  }
  spec = resolve(schema, spec);
  if (context.value) {
    const types = Array.isArray(spec.type) ? spec.type : [spec.type];
    const values = spec.enum || (types.includes('boolean') ? [true, false, null] : types.includes('null') ? [null] : []);
    return values.map(value => ({label: String(value), type:'constant', info: spec.description || ''}));
  }
  return Object.entries(spec.properties || {}).map(([key, child]) => {
    child = resolve(schema, child);
    const types = Array.isArray(child.type) ? child.type : [child.type];
    return {label:key, type:'property', detail: types.filter(t => t !== 'null').join(' / '),
      info:child.description || '', apply:key + ': '};
  });
}
