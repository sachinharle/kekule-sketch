const assert=require('assert');
const C=require('./src/chem.js'); global.Chem=C; const T=require('./src/chem3d.js');
// hydrogens
let m=C.parseSmiles('CC(=O)O'); C.layout(m); const nh=C.addHydrogens(m);
const p=C.formulaParts(m); console.log('addH', nh, p.formula, p.mass.toFixed(2), 'atoms', m.atoms.length);
assert.strictEqual(nh,4); assert.strictEqual(p.formula,'C2H4O2'); assert.strictEqual(m.atoms.length,8);
const rh=C.removeHydrogens(m); console.log('removeH', rh, C.formulaParts(m).formula, C.toSmiles(m));
assert.strictEqual(rh,4); assert.strictEqual(C.formulaParts(m).formula,'C2H4O2'); assert.strictEqual(C.toSmiles(m),'CC(=O)O');
let b=C.parseSmiles('c1ccccc1'); C.layout(b); C.addHydrogens(b); console.log('benzene+H', C.formulaParts(b).formula, 'smiles', C.toSmiles(b));
assert.strictEqual(C.formulaParts(b).formula,'C6H6');
// 3D: methane (ideal) and molfile roundtrip with z
const k=1.09/Math.sqrt(3), meth={atoms:[{el:'C',x:0,y:0,z:0,charge:0},{el:'H',x:k,y:k,z:k,charge:0},{el:'H',x:-k,y:-k,z:k,charge:0},{el:'H',x:-k,y:k,z:-k,charge:0},{el:'H',x:k,y:-k,z:-k,charge:0}],bonds:[1,2,3,4].map(i=>({a:0,b:i,order:1}))};
const mf=C.toMolfile(meth); const back=C.parseMolfile(mf);
console.log('3D roundtrip', back.is3d, back.atoms[1].z.toFixed(3), 'bond len kept', Math.hypot(back.atoms[1].x,back.atoms[1].y,back.atoms[1].z).toFixed(3));
assert.strictEqual(back.is3d,true); assert.ok(Math.abs(Math.hypot(back.atoms[1].x,back.atoms[1].y,back.atoms[1].z)-1.09)<0.001);
let r=T.check(back); console.log('methane check:', r.errors, r.warnings, r.items.map(i=>i.level+': '+i.msg));
assert.strictEqual(r.errors,0,'ideal methane must pass'); assert.strictEqual(r.warnings,0);
// broken: stretch one C-H, squash another H onto a third, flat molecule
const bad=JSON.parse(JSON.stringify(meth)); bad.atoms[1].x*=2; bad.atoms[1].y*=2; bad.atoms[1].z*=2; bad.atoms[3].x=bad.atoms[2].x+0.1; bad.atoms[3].y=bad.atoms[2].y; bad.atoms[3].z=bad.atoms[2].z;
r=T.check(bad); console.log('bad check:', r.errors, r.warnings); r.items.forEach(i=>console.log('  ',i.level,i.msg));
assert.ok(r.errors>=3,'broken methane must report overlap, bond length and angle errors');
const flat=T.check(m).items[0].msg; console.log('flat:', flat); assert.match(flat,/one plane/);
const noh=JSON.parse(JSON.stringify(meth)); noh.atoms=noh.atoms.slice(0,3); noh.bonds=noh.bonds.slice(0,2); const mh=T.check(noh).items.map(i=>i.msg); console.log('missing H:', mh); assert.ok(mh.some(x=>/implicit hydrogens/.test(x)));
// a sulfone sulfur has four partners, so it is tetrahedral (about 109.5 degrees), not linear
const tet=[[1,1,1],[-1,-1,1],[-1,1,-1],[1,-1,-1]].map(v=>v.map(x=>x/Math.sqrt(3)));
const sul={atoms:[{el:'S',x:0,y:0,z:0,charge:0}],bonds:[]};
['C','C','O','O'].forEach((el,i)=>{const d=el==='C'?1.77:1.44; sul.atoms.push({el,x:tet[i][0]*d,y:tet[i][1]*d,z:tet[i][2]*d,charge:0}); sul.bonds.push({a:0,b:i+1,order:el==='O'?2:1});});
const sa=T.check(sul).items.filter(i=>/Angle/.test(i.msg)).map(i=>i.msg); console.log('sulfone angles:', sa);
assert.deepStrictEqual(sa,[],'a tetrahedral sulfone must not be reported as a bad angle');
