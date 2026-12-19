// Runs Kekule Sketch's own chemistry code (src/chem.js, src/chem3d.js) over a batch of
// molecules and reports what it computes, with timings. Called by run_benchmark.py:
//   node bench/ks_batch.js input.json output.json
'use strict';
const fs = require('fs');
const path = require('path');
const C = require(path.join(__dirname, '..', 'src', 'chem.js'));
global.Chem = C;
const T = require(path.join(__dirname, '..', 'src', 'chem3d.js'));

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

// Warm up the JIT so the first molecules are not timed cold
for (const it of input.items.slice(0, 200)) run2D(it);

const t0 = process.hrtime.bigint();
const items = input.items.map(run2D);
const total2D = ms(t0);
const threeD = (input.threeD || []).map(run3D);

fs.writeFileSync(outFile, JSON.stringify({ node: process.version, total2D_ms: total2D, items, threeD }));
