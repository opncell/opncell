import {build} from 'esbuild';
import fs from 'node:fs';
import path from 'node:path';
const output=path.resolve('../../opncell/src/www/js/opncell/yaml-editor.js');
const result=await build({entryPoints:['yaml-editor.mjs'],bundle:true,minify:true,format:'iife',outfile:output,metafile:true});
const packages=new Map();
for(const name of Object.keys(result.metafile.inputs)) {
  if(!name.includes('node_modules/')) continue;
  let directory=path.dirname(path.resolve(name));
  while(directory!==path.dirname(directory) && !fs.existsSync(path.join(directory,'package.json'))) directory=path.dirname(directory);
  const pkg=JSON.parse(fs.readFileSync(path.join(directory,'package.json'),'utf8'));
  const license=['LICENSE','LICENSE.txt','LICENSE.md'].map(f=>path.join(directory,f)).find(f=>fs.existsSync(f));
  if(!license) throw new Error('Missing dependency license: '+pkg.name);
  packages.set(pkg.name,`${pkg.name} ${pkg.version}\n${fs.readFileSync(license,'utf8')}`);
}
fs.writeFileSync(output.replace(/\.js$/,'.LICENSES.txt'),[...packages].sort((a,b)=>a[0].localeCompare(b[0])).map(p=>p[1]).join('\n\n'));
console.log('Built YAML editor; licenses retained for '+packages.size+' bundled packages.');
