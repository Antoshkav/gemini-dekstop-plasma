const fs=require('node:fs'), path=require('node:path'), vm=require('node:vm');
const root=path.resolve('lib/resources/app');
const meta=JSON.parse(fs.readFileSync(path.join(root,'package.json')));
if (!fs.existsSync(path.join(root,meta.main))) throw Error('Нет main.js');
let n=0;
for(const name of fs.readdirSync(root, {recursive:true})) {
  if(!/\.(cjs|js)$/.test(name)) continue;
  try { new vm.Script(fs.readFileSync(path.join(root,name),'utf8'), {filename:name}); }
  catch(e) { console.error(name, e.message); process.exit(1); }
  n++;
}
console.log('Gemini '+meta.version+' · Electron '+process.versions.electron+' · JS-файлов проверено: '+n);
