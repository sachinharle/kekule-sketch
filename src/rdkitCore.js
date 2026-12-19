/* RDKit for Kekule Sketch: file formats, 3D coordinates, hydrogens in 3D and force-field energies.
   Uses RDKit's MinimalLib (WebAssembly), built with tools/rdkit-wasm/build.sh and bundled in src/vendor/rdkit.
   RDKit is BSD-3-Clause licensed; see src/vendor/rdkit/LICENSE-RDKit.txt. Runs in Node (main process worker or
   tests); the app calls it through src/rdkit.js. */
'use strict';
const path = require('path');

const VENDOR = path.join(__dirname, 'vendor', 'rdkit');

// [code, description, save-as extension]
const READ = [
  ['mol', 'MDL Molfile (V2000 or V3000)'], ['sdf', 'SD file (first structure)'], ['smi', 'SMILES'],
  ['pdb', 'Protein Data Bank'], ['mol2', 'Tripos Mol2'], ['inchi', 'InChI'],
];
const WRITE = [
  ['mol', 'MDL Molfile V2000', 'mol'], ['mol3000', 'MDL Molfile V3000', 'mol'], ['sdf', 'SD file', 'sdf'],
  ['smi', 'SMILES (canonical)', 'smi'], ['cxsmi', 'CXSMILES', 'smi'], ['inchi', 'InChI', 'inchi'],
  ['inchikey', 'InChIKey', 'txt'], ['pdb', 'Protein Data Bank', 'pdb'], ['xyz', 'XYZ coordinates', 'xyz'],
  ['cml', 'Chemical Markup Language', 'cml'],
];
const READ_ALIAS = { sd: 'sdf', mdl: 'mol', smiles: 'smi', ent: 'pdb', ml2: 'mol2', cxsmi: 'smi', cxsmiles: 'smi' };

let modP = null;
function load() {
  if (!modP) {
    const init = require(path.join(VENDOR, 'RDKit_minimal.js'));
    modP = init({ locateFile: (f) => path.join(VENDOR, f) }).then((m) => {
      if (typeof m.kekule_embed3d !== 'function') throw new Error('This RDKit build has no 3D support');
      if (m.disable_logging) m.disable_logging();
      return m;
    });
  }
  return modP;
}
const parse = (s) => { try { return JSON.parse(s); } catch (e) { return { ok: false, error: 'Bad reply from RDKit' }; } };

async function status() {
  const m = await load();
  return { found: true, version: m.version(), read: READ, write: WRITE };
}

// Convert text between formats. inFmt is a file extension or format code.
async function convert({ text, inFmt, outFmt }) {
  const m = await load();
  const i = READ_ALIAS[inFmt] || inFmt;
  if (!READ.some((f) => f[0] === i)) return { ok: false, error: 'Reading .' + inFmt + ' files is not supported. Supported: ' + READ.map((f) => f[0]).join(', ') };
  if (!WRITE.some((f) => f[0] === outFmt)) return { ok: false, error: 'Writing ' + outFmt + ' is not supported' };
  return parse(m.kekule_convert(text, i, outFmt));
}

// 3D coordinates (ETKDGv3), with hydrogens, then MMFF94 (or UFF) minimization unless minimize is false.
async function gen3d(molblock, opts) {
  const m = await load();
  const o = Object.assign({ minimize: true, seed: 42 }, opts || {});
  return parse(m.kekule_embed3d(molblock, JSON.stringify(o)));
}

async function addHs3d(molblock) { const m = await load(); return parse(m.kekule_add_hs_3d(molblock)); }

async function energy(molblock) { const m = await load(); return parse(m.kekule_energy(molblock)); }

module.exports = { status, convert, gen3d, addHs3d, energy, READ, WRITE };
