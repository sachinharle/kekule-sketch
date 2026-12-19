// Runs Kekule Sketch's own chemistry code (src/chem.js, src/chem3d.js) and its bundled RDKit
// (src/rdkitCore.js) over a batch of molecules and reports what they compute, with timings.
// Called by run_benchmark.py:
//   node bench/ks_batch.js input.json output.json
'use strict';
const fs = require('fs');
const path = require('path');
const C = require(path.join(__dirname, '..', 'src', 'chem.js'));
global.Chem = C;
const T = require(path.join(__dirname, '..', 'src', 'chem3d.js'));
const R = require(path.join(__dirname, '..', 'src', 'rdkitCore.js'));

const ms = (t0) => Number(process.hrtime.bigint() - t0) / 1e6;
const [inFile, outFile] = process.argv.slice(2);
const input = JSON.parse(fs.readFileSync(inFile, 'utf8'));

function counts(mol) {
  const p = C.formulaParts(mol);
  return { counts: p.counts, charge: p.charge, mass: p.mass, formula: p.formula };
}

function run2D(item) {
  const r = { id: item.id };
  try {
    let t0 = process.hrtime.bigint();
    const mol = C.parseSmiles(item.smiles);
    r.t_parse = ms(t0);
    Object.assign(r, counts(mol));
    t0 = process.hrtime.bigint(); C.layout(mol); r.t_layout = ms(t0);
    t0 = process.hrtime.bigint(); r.smiles_out = C.toSmiles(mol); r.t_smiles = ms(t0);
    t0 = process.hrtime.bigint(); r.molfile_out = C.toMolfile(mol); r.t_molfile = ms(t0);
    r.ok = true;
  } catch (e) {
    r.ok = false; r.error = String(e.message || e);
  }
  if (item.molblock) {
    try {
      const t0 = process.hrtime.bigint();
      const m = C.parseMolfile(item.molblock);
      r.t_molfile_in = ms(t0);
      r.molfile_in = counts(m);
    } catch (e) {
      r.molfile_in_error = String(e.message || e);
    }
  }
  return r;
}

function run3D(item) {
  try {
    const m = C.parseMolfile(item.molblock);
    const t0 = process.hrtime.bigint();
    const res = T.check(m);
    return { id: item.id, kind: item.kind, ok: true, t_check: ms(t0), errors: res.errors, warnings: res.warnings,
      items: res.items.filter((i) => i.level !== 'ok').map((i) => i.level + ': ' + i.msg) };
  } catch (e) {
    return { id: item.id, kind: item.kind, ok: false, error: String(e.message || e) };
  }
}

// File formats through the bundled RDKit: the app's Molfile out to each format and back, plus InChI
async function runFormats(item) {
  const r = { id: item.id, back: {} };
  try {
    const mol = C.parseSmiles(item.smiles); C.layout(mol);
    const mb = C.toMolfile(mol); r.molblock = mb;
    for (const fmt of ['sdf', 'mol3000']) {
      const out = await R.convert({ text: mb, inFmt: 'mol', outFmt: fmt });
      if (!out.ok) { r.back[fmt] = { error: out.error }; continue; }
      const back = await R.convert({ text: out.text, inFmt: fmt === 'mol3000' ? 'mol' : fmt, outFmt: 'mol' });
      r.back[fmt] = back.ok ? { molblock: back.text } : { error: back.error };
    }
    const inchi = await R.convert({ text: mb, inFmt: 'mol', outFmt: 'inchi' });
    r.inchi = inchi.ok ? inchi.text.trim() : null; if (!inchi.ok) r.inchi_error = inchi.error;
    r.ok = true;
  } catch (e) { r.ok = false; r.error = String(e.message || e); }
  return r;
}

// Generate 3D as the app does it: drawing -> Molfile -> RDKit ETKDGv3 + MMFF94 -> the app's 3D check
async function runGen3D(item) {
  const r = { id: item.id };
  try {
    const mol = C.parseSmiles(item.smiles); C.layout(mol);
    r.input = C.toMolfile(mol);
    const t0 = process.hrtime.bigint();
    const g = await R.gen3d(r.input, { minimize: true, seed: 42 });
    r.t_gen3d = ms(t0);
    if (!g.ok) { r.ok = false; r.error = g.error; return r; }
    Object.assign(r, { ok: true, molblock: g.text, energy: g.energy, forcefield: g.forcefield, minimizedWith: g.minimizedWith });
    // PDB is a 3D format, so its round trip is tested on the 3D structure
    const pdb = await R.convert({ text: g.text, inFmt: 'mol', outFmt: 'pdb' });
    const back = pdb.ok ? await R.convert({ text: pdb.text, inFmt: 'pdb', outFmt: 'mol' }) : pdb;
    r.pdb_back = back.ok ? back.text : null;
    const c = T.check(C.parseMolfile(g.text));
    r.errors = c.errors; r.warnings = c.warnings; r.items = c.items.filter((i) => i.level !== 'ok').map((i) => i.level + ': ' + i.msg);
  } catch (e) { r.ok = false; r.error = String(e.message || e); }
  return r;
}

(async () => {
  // Warm up the JIT so the first molecules are not timed cold
  for (const it of (input.items || []).slice(0, 200)) run2D(it);
  const t0 = process.hrtime.bigint();
  const items = (input.items || []).map(run2D);
  const total2D = ms(t0);
  const threeD = (input.threeD || []).map(run3D);
  const formats = [];
  for (const it of input.formats || []) formats.push(await runFormats(it));
  const gen3d = [];
  for (const it of input.gen3d || []) gen3d.push(await runGen3D(it));
  const rdkit = (input.formats || input.gen3d) ? (await R.status()).version : null;
  fs.writeFileSync(outFile, JSON.stringify({ node: process.version, rdkit, total2D_ms: total2D, items, threeD, formats, gen3d }));
})().catch((e) => { console.error(e); process.exit(1); });
