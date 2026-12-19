# Benchmark

This folder measures how well Kekule Sketch reads, computes, converts and builds structures. It tests the app's
own chemistry code (`src/chem.js`, `src/chem3d.js`) and its bundled RDKit (`src/rdkitCore.js`, WebAssembly). The
reference is native [RDKit](https://www.rdkit.org) under Python. If [Open Babel](https://openbabel.org) is installed,
its 3D structures are also tested for comparison, since Kekule Sketch used Open Babel before version 1.0.4. The
latest results are in [RESULTS.md](RESULTS.md), with the raw numbers in [results.json](results.json).

## Running it

You need Node.js and Python 3 with RDKit. Open Babel's `obabel` is optional.

```bash
pip install rdkit
```

```bash
npm run bench
```

It takes about two minutes. `python3 bench/run_benchmark.py --n3d 0` skips the 3D parts. The results are the same
on every run, apart from the timings and the Open Babel comparison, which is not fully repeatable.

## Data

`data/nci_first_5k.smi` holds the first 4,999 structures of the NCI Open Database, as shipped with RDKit
(`rdkit/Data/NCI/first_5K.smi`). The NCI data is in the public domain. They are mostly drug-like and screening
compounds, with some salts, metal complexes and radicals. None have stereochemistry or isotope labels.

## What is measured

`ks_batch.js` runs Kekule Sketch's code under Node.js. `run_benchmark.py` computes the reference values with native
RDKit and compares.

| Measure | How |
|---|---|
| Coverage | Share of molecules Kekule Sketch reads from SMILES, and why the rest are rejected |
| Formula and charge | Element counts (hydrogens included) and net charge, compared with RDKit. Counts are compared, not formula strings, because the two write charges differently (`Fe2+` and `Fe+2`) |
| Molecular weight | Difference from RDKit's `MolWt`. Small differences come from different atomic weight tables |
| SMILES and Molfile round trips | Kekule Sketch writes the structure. RDKit reads it back and compares canonical SMILES with the original, stereo and isotopes removed |
| Molfile import | Kekule Sketch reads RDKit's V2000 Molfile. Its formula and charge are compared with RDKit's |
| File formats | The app's Molfile is converted by the bundled RDKit to SD file and Molfile V3000 and back, and compared as above. PDB is a 3D format, so it is tested on the 3D structures below. The app's InChI is compared with native RDKit's InChI for the same Molfile, and with the InChI of the original SMILES with stereo layers left out (a 2D drawing fixes E/Z of double bonds, the SMILES does not) |
| 2D layout | Kekule Sketch's coordinates and RDKit's `Compute2DCoords`, scored the same way: atom clashes (unbonded atoms closer than 0.4 bond lengths), bond crossings, and the spread of bond lengths (coefficient of variation) |
| Speed | Time for each step per molecule, after a warm-up, as median, 95th percentile and slowest |
| Generate 3D | 300 random molecules with 3 to 40 heavy atoms, seeded so the same ones are picked each run. Each is drawn from SMILES, laid out, and given 3D coordinates as the app does it: ETKDGv3 with seed 42, then MMFF94 (or UFF). Checks: the structure is unchanged; the coordinates match native RDKit run with the same settings; where they differ, the MMFF94 energies of the two; the app's MMFF94 energy matches native RDKit's for the same coordinates; time, against Open Babel's `--gen3d` |
| 3D check | The app's 3D check on those structures, on two broken copies of each (one bond stretched by 0.8 Å; one atom placed 0.3 Å from an atom it is not bonded to), and on Open Babel's structures for comparison |

## What it found

Runs of this benchmark found three bugs, all fixed in 1.0.4:

- **Molfile export lost unusual valences.** Radicals and other bracket atoms with an unusual hydrogen count, such as
  `[I]` in `Cl[I]Cl` or `[S]` in `C[S](=O)=O`, were written without the valence field. Other programs then added
  hydrogens to them. Nine molecules changed this way. Kekule Sketch now writes and reads the valence field.
- **The 3D check reported sulfones and sulfonic acids as bad.** Sulfur with two double bonds was expected to be
  linear (180°), so every `S(=O)(=O)` group was reported. The check now treats any atom with four partners as
  tetrahedral.
- **Generate 3D put the ions of a salt on top of each other.** RDKit's ETKDG embeds each fragment on its own. The
  app now places the fragments side by side. Before the fix, 8 of the 300 structures failed the 3D check; after it, 1.

What the results show about RDKit as the 3D engine, against Open Babel before 1.0.4:

- RDKit built all 300 structures, with bonds and charges unchanged. The app's 3D check passed 299 of them, against
  292 to 294 of 300 from Open Babel (its results vary a little between runs). The one RDKit failure has two oxygens 1.56 Å apart. Open Babel's failures include
  phosphorus drawn with a 180° angle, and C–C bonds of 2 Å.
- RDKit took a median of 15 ms per molecule, Open Babel about 95 ms.
- For 78% of molecules the app's coordinates are the same as native RDKit's with the same seed. For the rest, small
  floating-point differences between WebAssembly and native code lead to a different conformer; its MMFF94 energy is
  within 1 kcal/mol of native RDKit's for most of them.

Known limits:

- **2D layouts.** Kekule Sketch's 2D layouts have more atom clashes and bond crossings than RDKit's, mostly in large
  ring systems and crowded molecules. They can be tidied by hand in the editor.
- **3D check warnings.** Most warnings on good structures are O…H contacts of 1.5–1.8 Å, which are intramolecular
  hydrogen bonds; the check does not recognise hydrogen bonds yet.
- **3D check, metals.** Bonds to metal atoms are not length-checked, because their lengths vary too much.
- **Metallocenes.** Ferrocenes account for the remaining Molfile, SD file, V3000 and InChI failures. Native RDKit
  cannot process them either.
