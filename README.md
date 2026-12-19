# Kekule Sketch

[![Tests](https://github.com/sachinmitwpu/kekule-sketch/actions/workflows/test.yml/badge.svg)](https://github.com/sachinmitwpu/kekule-sketch/actions/workflows/test.yml)
[![Latest release](https://img.shields.io/github/v/release/sachinmitwpu/kekule-sketch)](https://github.com/sachinmitwpu/kekule-sketch/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/sachinmitwpu/kekule-sketch/total)](https://github.com/sachinmitwpu/kekule-sketch/releases)
[![License: MIT](https://img.shields.io/github/license/sachinmitwpu/kekule-sketch)](LICENSE)
[![Electron](https://img.shields.io/github/package-json/dependency-version/sachinmitwpu/kekule-sketch/dev/electron?logo=electron&label=electron)](https://www.electronjs.org/)
[![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-blue)](https://github.com/sachinmitwpu/kekule-sketch/releases)
[![Open Babel: optional](https://img.shields.io/badge/Open%20Babel-optional-lightgrey)](https://openbabel.org/)
[![Last commit](https://img.shields.io/github/last-commit/sachinmitwpu/kekule-sketch)](https://github.com/sachinmitwpu/kekule-sketch/commits/main)
[![Stars](https://img.shields.io/github/stars/sachinmitwpu/kekule-sketch?style=social)](https://github.com/sachinmitwpu/kekule-sketch/stargazers)

A desktop chemical structure editor built with Electron. All chemistry code (valence rules, formula/mass,
SMILES and Molfile I/O, 2D layout) is original and written from scratch. It contains no code from any other editor.

![Kekule Sketch showing ibuprofen with a wedge bond at its stereocentre, with the formula, molecular weight, SMILES and the Open Babel panel](docs/screenshot.png)

## Run
    npm install
    npm start          # launch the app
    npm test           # core, 3D check, Open Babel plumbing and wedge/hash bond tests (no Electron or Open Babel needed)
    npm run dist       # build an installer for your OS (electron-builder)

## Open Babel (optional, recommended)
Install Open Babel 3.x separately (openbabel.org, `brew install open-babel`, `apt install openbabel`, or the Windows installer).
The app finds `obabel` on your PATH automatically; otherwise use **Set path** in the Open Babel panel.
It runs `obabel` as a separate program, so Open Babel's GPL license applies to it, not to this app's code.
Without it the app still works, with built-in Molfile and SMILES only.

With Open Babel you get:
- **Export** to every format your Open Babel build can write (SDF, MOL2, PDB, XYZ, CML, InChI, InChIKey, canonical SMILES and more)
- **Open** any format Open Babel can read
- **Generate 3D** (`--gen3d`, plus optional MMFF94 minimization) and **Add H** on a 3D structure (`-h`)
- An MMFF94 energy line in the 3D check, if `obenergy` is installed alongside

## Hydrogens, 3D and checking
- **Add H / Remove H** work on the 2D drawing with built-in code (hydrogens are placed in free space around each atom).
- **Generate 3D** sends the drawing to Open Babel and opens the result in the **3D** view (drag to rotate, scroll to zoom).
- **Check 3D** runs built-in checks: overlapping atoms, bond lengths against covalent radii, angles, planarity of double-bonded
  centres, missing hydrogens, and close non-bonded contacts. Click a finding to highlight the atoms in the 3D view.
  Open Babel does not do this check; it is this app's own code and uses rule-of-thumb thresholds, not a force-field validation.

![The 3D view showing ibuprofen generated with Open Babel, with the 3D check passed and its MMFF94 energy](docs/screenshot-3d.png)

## Features
- Canvas: single/double/triple bonds, wedge and hashed stereo bonds, atoms (C N O S P F Cl Br I H), rings (3-7, benzene), charges, eraser, move, pan, zoom
- Live formula, molecular weight, net charge, valence warnings (red circle)
- SMILES and Molfile (V2000) import/export, with aromatic SMILES kekulized on load; wedge/hash stereo flags are kept in Molfiles
- Clean up 2D layout, fit to window, undo/redo, PNG export

## Wedge and hashed bonds
- Pick the **Wedge** or **Hashed** tool and click a single bond to convert it. Double and triple bonds are refused.
- Clicking a bond that already has that style flips it (inward wedge): the narrow end, the stereocentre, moves to the other atom.
- Choosing a different stereo tool switches a wedge to a hash and back; setting the order with 1/2/3 clears the stereo flag.
- Stereo flags survive atom removal and Molfile save/load (V2000 bond stereo 1 = wedge, 6 = hash).
- The wedge rules live in `src/wedgeBonds.js` as pure functions, so they are tested under plain Node.

## Shortcuts
Hover an atom: C N O S P F, L=Cl, B=Br, I, H set the element; + / - change the charge; Delete removes it.
Hover a bond: 1 / 2 / 3 set the order; W makes a single bond a wedge; Delete removes it.
Ctrl/Cmd+Z undo, Ctrl/Cmd+Shift+Z redo, Ctrl/Cmd+L clean up, Ctrl/Cmd+0 fit, right-drag or Move tool to pan, wheel to zoom.

## Limits
Binary output formats are not supported. Wedge and hashed bonds are drawn and saved, but there is no E/Z or R/S perception, no query atoms/R-groups, no reaction arrows, no selection box.
Aromatic rings are stored in Kekule form. Layout of large fused or bridged systems is approximate.

## Changelog
- **1.0.2** (December 2026)
  - Molfile/SDF import no longer trims the text before parsing, so a blank title line no longer shifts the counts line
  - 3D check: angles of 50-70° inside 3- and 4-membered rings are no longer flagged as errors
  - New app icon
  - Windows installer and Linux AppImage, alongside the macOS build
  - Electron updated to 45.7.0
  - MIT license added
- **1.0.1** (December 2026)
  - Wedge, hashed and inward (flipped) wedge bonds, with toolbar tools, the W shortcut and Molfile support
  - `minimatch` pinned to 11.0.9 through npm overrides to clear audit findings
- **1.0.0**: first release. Structure editor with Open Babel integration, hydrogens, 2D to 3D and 3D check

## Contributing
Bug reports, chemistry corrections and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [Code of Conduct](CODE_OF_CONDUCT.md).

## License
MIT, see [LICENSE](LICENSE). Open Babel, if you install it, is a separate program under the GPL.
