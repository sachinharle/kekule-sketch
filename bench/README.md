# Benchmark

This folder measures how well Kekule Sketch's own chemistry code (`src/chem.js` and `src/chem3d.js`) reads,
computes and writes structures. The reference is [RDKit](https://www.rdkit.org), and [Open Babel](https://openbabel.org)
is used to make 3D structures. The latest results are in [RESULTS.md](RESULTS.md), with the raw numbers in
[results.json](results.json).

## Running it

You need Node.js, Python 3 with RDKit, and Open Babel's `obabel` for the 3D part.

```bash
pip install rdkit
```

```bash
npm run bench
```

It takes about a minute. `python3 bench/run_benchmark.py --n3d 0` skips the 3D part. Open Babel's 3D generation is
not fully repeatable, so the 3D numbers move by a structure or two between runs. The rest of the results are the same
each run, apart from the timings.

## Data

`data/nci_first_5k.smi` holds the first 4,999 structures of the NCI Open Database, as shipped with RDKit
(`rdkit/Data/NCI/first_5K.smi`). The NCI data is in the public domain. They are mostly drug-like and screening
compounds, with some salts, metal complexes and radicals. None have stereochemistry or isotope labels.

## What is measured

`ks_batch.js` runs Kekule Sketch's code under Node.js. `run_benchmark.py` computes the reference values with RDKit
and compares.

| Measure | How |
|---|---|
| Coverage | Share of molecules Kekule Sketch reads from SMILES, and why the rest are rejected |
| Formula and charge | Element counts (hydrogens included) and net charge, compared with RDKit. Counts are compared, not formula strings, because the two write charges differently (`Fe2+` and `Fe+2`) |
| Molecular weight | Difference from RDKit's `MolWt`. Small differences come from different atomic weight tables |
| SMILES round trip | Kekule Sketch writes SMILES. RDKit reads it back and compares canonical SMILES with the original, stereo and isotopes removed |
| Molfile round trip | The same, for the Molfile Kekule Sketch writes |
| Molfile import | Kekule Sketch reads RDKit's V2000 Molfile. Its formula and charge are compared with RDKit's |
| 2D layout | Kekule Sketch's coordinates and RDKit's `Compute2DCoords`, scored the same way: atom clashes (unbonded atoms closer than 0.4 bond lengths), bond crossings, and the spread of bond lengths (coefficient of variation) |
| Speed | Time for each step per molecule, after a warm-up, as median, 95th percentile and slowest |
| 3D check | 300 random molecules with 3 to 40 heavy atoms, seeded so the same ones are picked each run. Open Babel makes 3D structures with `--gen3d -h`. Each is checked as made, then with one bond stretched by 0.8 Å, and with one atom placed 0.3 Å from an atom it is not bonded to |

## What it found

The first run found two bugs, both fixed in 1.0.4:

- **Molfile export lost unusual valences.** Radicals and other bracket atoms with an unusual hydrogen count, such as
  `[I]` in `Cl[I]Cl` or `[S]` in `C[S](=O)=O`, were written without the valence field. Other programs then added
  hydrogens to them. Nine molecules changed this way. Kekule Sketch now writes and reads the valence field.
- **The 3D check reported sulfones and sulfonic acids as bad.** Sulfur with two double bonds was expected to be
  linear (180°), so every `S(=O)(=O)` group was reported. The check now treats any atom with four partners as
  tetrahedral. This cut the false alarms on Open Babel's structures from 21 to 6 or 7 of 300.

Known limits shown by the results:

- **2D layouts.** Kekule Sketch's 2D layouts have more atom clashes and bond crossings than RDKit's, mostly in large
  ring systems and crowded molecules. They can be tidied by hand in the editor.
- **3D check, Open Babel structures.** Most remaining errors on Open Babel's structures are real faults in those
  structures. Examples are phosphorus atoms drawn with a 180° angle and C–C bonds of 1.7–2.0 Å, which RESULTS.md
  lists. Most warnings are O…H contacts of 1.5–1.8 Å, which are intramolecular hydrogen bonds; the check does not
  recognise hydrogen bonds yet.
- **3D check, metals.** Bonds to metal atoms are not length-checked, because their lengths vary too much.
- **Metallocenes.** These remain the one Molfile round-trip failure and the one Molfile import failure; both are
  ferrocenes.
