import assert from 'node:assert/strict';
import fs from 'node:fs';
import {optionsAt, contextAt} from './yaml-completion.mjs';
const schema=JSON.parse(fs.readFileSync(new URL('../../opncell/src/opnsense/scripts/opncell/open5gs-overrides.schema.json',import.meta.url)));
assert(optionsAt(schema,'',0).some(o=>o.label==='smf'));
for(const text of ['smf:\n  smf:\n    ', 'smf:\n  smf:\n    mt']) {
 assert(optionsAt(schema,text,text.length).some(o=>o.label==='mtu'),JSON.stringify(contextAt(text,text.length)));
}
let text='upf:\n  logger:\n    level: ';
assert(optionsAt(schema,text,text.length).some(o=>o.label==='debug'));
text='amf:\n  amf:\n    ngap:\n      server:\n        - ';
assert(optionsAt(schema,text,text.length).some(o=>o.label==='address'),JSON.stringify(contextAt(text,text.length)));
text='smf: {smf: {mtu: 1400, ';
assert(optionsAt(schema,text,text.length).some(o=>o.label==='dns'),JSON.stringify(contextAt(text,text.length)));
console.log('Schema completion tests passed');
