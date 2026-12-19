// Tests for the bundled RDKit (src/rdkitCore.js through src/rdkit.js, which runs it in a worker thread)
const assert = require('assert');
const C = require('./src/chem.js'); global.Chem = C;
const T = require('./src/chem3d.js');
const R = require('./src/rdkit.js');

(async () => {
  const st = await R.status();
  console.log('RDKit', st.version, '| read', st.read.map((f) => f[0]).join(','), '| write', st.write.map((f) => f[0]).join(','));
  assert.ok(st.found && /^\d{4}\.\d\d\.\d+/.test(st.version));

  const eth = C.parseSmiles('CCO'); C.layout(eth); const molblock = C.toMolfile(eth);

  // formats
  const inchi = await R.convert({ text: molblock, inFmt: 'mol', outFmt: 'inchi' });
  console.log('InChI', inchi.text.trim()); assert.strictEqual(inchi.text.trim(), 'InChI=1S/C2H6O/c1-2-3/h3H,2H2,1H3');
  const key = await R.convert({ text: molblock, inFmt: 'mol', outFmt: 'inchikey' });
  console.log('InChIKey', key.text.trim()); assert.strictEqual(key.text.trim(), 'LFQSCWFLJHTTHZ-UHFFFAOYSA-N');
  for (const fmt of ['pdb', 'sdf', 'mol3000']) {
    const out = await R.convert({ text: molblock, inFmt: 'mol', outFmt: fmt });
    const back = await R.convert({ text: out.text, inFmt: fmt === 'mol3000' ? 'mol' : fmt, outFmt: 'mol' });
    const f = C.formulaParts(C.parseMolfile(back.text)).formula;
    console.log(fmt, 'round trip', out.ok, back.ok, f); assert.ok(out.ok && back.ok); assert.strictEqual(f, 'C2H6O');
  }
  const fromSmi = await R.convert({ text: 'c1ccccc1O phenol\n', inFmt: 'smi', outFmt: 'mol' });
  assert.strictEqual(C.formulaParts(C.parseMolfile(fromSmi.text)).formula, 'C6H6O');
  const bad = await R.convert({ text: 'not a molecule', inFmt: 'pdb', outFmt: 'mol' });
  const unsupported = await R.convert({ text: molblock, inFmt: 'cdx', outFmt: 'mol' });
  console.log('errors:', bad.error, '|', unsupported.error);
  assert.strictEqual(bad.ok, false); assert.strictEqual(unsupported.ok, false);

  // 3D: ETKDG plus MMFF94, then the app's own 3D check must pass
  const ibu = C.parseSmiles('CC(C)Cc1ccc(cc1)C(C)C(=O)O'); C.layout(ibu);
  const g = await R.gen3d(C.toMolfile(ibu), { minimize: true });
  const m3 = C.parseMolfile(g.text), chk = T.check(m3);
  console.log('gen3d', g.ok, 'atoms', m3.atoms.length, 'is3d', !!m3.is3d, g.minimizedWith, g.energy && g.energy.toFixed(2), '| check', chk.errors, chk.warnings);
  assert.ok(g.ok && m3.is3d); assert.strictEqual(m3.atoms.length, 33); assert.strictEqual(g.minimizedWith, 'MMFF94');
  assert.strictEqual(C.formulaParts(m3).formula, 'C13H18O2'); assert.strictEqual(chk.errors, 0, '3D check must pass on RDKit output');
  const g2 = await R.gen3d(C.toMolfile(ibu), { minimize: true });
  assert.strictEqual(g2.text, g.text, 'same seed must give the same coordinates');

  const e = await R.energy(g.text);
  console.log('energy', e.forcefield, e.energy.toFixed(2), e.unit); assert.ok(e.ok && Math.abs(e.energy - g.energy) < 1e-3);

  // hydrogens placed in 3D
  const heavy = C.parseMolfile(g.text); C.removeHydrogens(heavy);
  const h = await R.addHs3d(C.toMolfile(heavy)); const hm = C.parseMolfile(h.text);
  console.log('addHs3d', h.ok, hm.atoms.length, 'H z-spread', Math.max(...hm.atoms.map((a) => a.z)) - Math.min(...hm.atoms.map((a) => a.z)) > 1);
  assert.ok(h.ok); assert.strictEqual(hm.atoms.length, 33); assert.strictEqual(T.check(hm).errors, 0);

  // a salt: the two ions must not be placed on top of each other
  const salt = C.parseSmiles('C[NH3+].[O-]C(=O)c1ccccc1'); C.layout(salt);
  const gs = await R.gen3d(C.toMolfile(salt), { minimize: true }); const sc = T.check(C.parseMolfile(gs.text));
  console.log('salt gen3d', gs.ok, '| check', sc.errors, sc.warnings);
  assert.ok(gs.ok); assert.strictEqual(sc.errors, 0, 'fragments of a salt must not overlap');

  console.log('all RDKit tests passed');
  process.exit(0);
})().catch((e) => { console.error(e); process.exit(1); });
