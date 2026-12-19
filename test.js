const C = require('./src/chem.js');
const tests = {
  ethanol:['CCO','C2H6O',46.07],
  benzene:['c1ccccc1','C6H6',78.11],
  aspirin:['CC(=O)Oc1ccccc1C(=O)O','C9H8O4',180.16],
  caffeine:['Cn1cnc2c1c(=O)n(C)c(=O)n2C','C8H10N4O2',194.19],
  ammonium:['[NH4+]','H4N+',18.04],
  naphthalene:['c1ccc2ccccc2c1','C10H8',128.17],
  pyrrole:['c1cc[nH]c1','C4H5N',67.09],
  acetate:['CC(=O)[O-]','C2H3O2-',59.04],
  nitro:['C[N+](=O)[O-]','CH3NO2',61.04],
  cyclohexane:['C1CCCCC1','C6H12',84.16],
};
let bad=0;
for (const [k,[s,f,m]] of Object.entries(tests)) {
  const mol=C.parseSmiles(s); const p=C.formulaParts(mol);
  C.layout(mol);
  const lens=mol.bonds.map(b=>Math.hypot(mol.atoms[b.a].x-mol.atoms[b.b].x,mol.atoms[b.a].y-mol.atoms[b.b].y));
  let mind=1e9; for(let i=0;i<mol.atoms.length;i++)for(let j=i+1;j<mol.atoms.length;j++)mind=Math.min(mind,Math.hypot(mol.atoms[i].x-mol.atoms[j].x,mol.atoms[i].y-mol.atoms[j].y));
  const out=C.toSmiles(mol);
  const re=C.formulaParts(C.parseSmiles(out));
  const mf=C.parseMolfile(C.toMolfile(mol)); const pf=C.formulaParts(mf);
  // formula and mass, plus SMILES and Molfile round trips, must all match
  const ok = p.formula===f && Math.abs(p.mass-m)<0.02 && re.formula===f && pf.formula===f;
  if(!ok) bad++;
  console.log(ok?'OK  ':'FAIL',k,p.formula,p.mass.toFixed(2),'| out',out,'| rt',re.formula===f,pf.formula===f,'| bond',Math.min(...lens).toFixed(2),Math.max(...lens).toFixed(2),'minDist',mind.toFixed(2));
}
console.log(bad?'FAILURES '+bad:'all formula checks passed');
if(bad) process.exitCode=1;

// Bracket atoms with an unusual hydrogen count (radicals) keep it through a Molfile, via the valence field
const vtests=[['C[S](=O)=O','CH3O2S'],['Cl[I]Cl','Cl2I'],['[CH2]C','C2H5']];
for (const [s,f] of vtests) {
  const mf=C.toMolfile(C.parseSmiles(s));
  const got=C.formulaParts(C.parseMolfile(mf)).formula;
  const wrote=/^ +\S+ +\S+ +\S+ [A-Z][a-z]? +0  0  0  0  0 +[1-9]/m.test(mf);
  const ok=got===f && wrote;
  console.log(ok?'OK  ':'FAIL','valence field',s,got);
  if(!ok) process.exitCode=1;
}

// A V3000 Molfile is refused clearly by the built-in reader (the app then passes it to RDKit), not read as empty
require("assert").throws(()=>C.parseMolfile('\n  RDKit\n\n  0  0  0  0  0  0  0  0  0  0999 V3000\nM  V30 BEGIN CTAB\nM  V30 COUNTS 1 0 0 0 0\nM  END\n'), /V3000/);
console.log('OK   V3000 Molfile refused by the built-in reader');
