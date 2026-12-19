const assert=require('assert');
const B=require('./src/babel.js'), C=require('./src/chem.js');
(async()=>{
  const loc=await B.locate(__dirname + '/tests/fake-obabel'); console.log('locate',loc); assert.strictEqual(loc.found,true);
  const none=await B.locate('/nonexistent/obabel'); console.log('missing ->',none.found,none.path||''); assert.ok(!none.found || none.path!=='/nonexistent/obabel','a bad path must not be reported as found'); // falls back to obabel on PATH if installed
  const f=await B.formats(loc.path); console.log('formats read',f.read.map(x=>x[0]).join(','),'| write',f.write.length); assert.ok(f.read.length>0 && f.write.length>0);
  const m=C.parseSmiles('CCO'); C.layout(m); const text=C.toMolfile(m);
  const r=await B.convert(loc.path,{text,inFmt:'mol',outFmt:'mol',args:['--gen3d']});
  const m3=C.parseMolfile(r.text); console.log('convert ok',r.ok,'is3d',!!m3.is3d,'log',r.log); assert.strictEqual(r.ok,true); assert.ok(m3.is3d,'--gen3d result must be 3D');
  const bad=await B.convert(loc.path,{text,inFmt:'mol',outFmt:'mol',args:['--bad']}); console.log('failure handled',bad.ok,bad.error); assert.strictEqual(bad.ok,false);
})().catch(e=>{ console.error(e); process.exitCode=1; });
