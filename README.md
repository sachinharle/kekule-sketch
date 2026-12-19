# Kekule Sketch

[![Tests](https://github.com/sachinmitwpu/kekule-sketch/actions/workflows/test.yml/badge.svg)](https://github.com/sachinmitwpu/kekule-sketch/actions/workflows/test.yml)
[![Latest release](https://img.shields.io/github/v/release/sachinmitwpu/kekule-sketch)](https://github.com/sachinmitwpu/kekule-sketch/releases/latest)
[![Release date](https://img.shields.io/github/release-date/sachinmitwpu/kekule-sketch)](https://github.com/sachinmitwpu/kekule-sketch/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/sachinmitwpu/kekule-sketch/total)](https://github.com/sachinmitwpu/kekule-sketch/releases)
[![License: MIT](https://img.shields.io/github/license/sachinmitwpu/kekule-sketch)](LICENSE)
[![Electron](https://img.shields.io/github/package-json/dependency-version/sachinmitwpu/kekule-sketch/dev/electron?logo=electron&label=electron)](https://www.electronjs.org/)
[![Platforms: macOS (Apple silicon, Intel), Windows, Linux](https://img.shields.io/badge/platform-macOS%20%28Apple%20silicon%20%26%20Intel%29%20%7C%20Windows%20%7C%20Linux-blue)](#install)
[![Open Babel: needed for file conversion](https://img.shields.io/badge/Open%20Babel-needed%20for%20file%20conversion-orange)](#open-babel)
[![Last commit](https://img.shields.io/github/last-commit/sachinmitwpu/kekule-sketch)](https://github.com/sachinmitwpu/kekule-sketch/commits/main)
[![Stars](https://img.shields.io/github/stars/sachinmitwpu/kekule-sketch?style=social)](https://github.com/sachinmitwpu/kekule-sketch/stargazers)

A desktop chemical structure editor built with Electron. All chemistry code (valence rules, formula/mass,
SMILES and Molfile I/O, 2D layout) is original and written from scratch. It contains no code from any other editor.

![Kekule Sketch showing ibuprofen with a wedge bond at its stereocentre, with the formula, molecular weight, SMILES and the Open Babel panel](docs/screenshot.png)

**Contents**

- [Install](#install)
- [Open Babel](#open-babel)
- [Run from source](#run-from-source)
- [Hydrogens, 3D and checking](#hydrogens-3d-and-checking)
- [Features](#features)
- [Wedge and hashed bonds](#wedge-and-hashed-bonds)
- [Keyboard shortcuts](#keyboard-shortcuts)
- [Limits](#limits)
- [Benchmarks](#benchmarks)
- [FAQ](#faq)
- [Changelog](#changelog)
- [Contributing](#contributing)
- [Citing](#citing)
- [License](#license)

## Install
Download the file for your computer from the [latest release](https://github.com/sachinmitwpu/kekule-sketch/releases/latest):

| Your computer | File |
|---|---|
| Mac with Apple silicon (M1 or later) | `Kekule.Sketch-<version>-arm64.dmg` |
| Mac with an Intel processor | `Kekule.Sketch-<version>-x64.dmg` (from version 1.0.3) |
| Windows | `Kekule.Sketch.Setup.<version>.exe` |
| Linux | `Kekule.Sketch-<version>.AppImage` |

The installers are not signed with a paid developer certificate, so your computer warns you the first time:

- **macOS:** open the `.dmg` and drag Kekule Sketch to Applications. The first time you open it, macOS says *"Apple could not verify "Kekule Sketch" is free of malware"*. Click **Done** (not Move to Trash), go to **System Settings → Privacy & Security**, scroll down to *"Kekule Sketch" was blocked* and click **Open Anyway**, then enter your password and click **Open Anyway** again. You only do this once. Version 1.0.2 and earlier may instead say the app "is damaged"; see the [FAQ](#faq).
- **Windows:** run the installer. If you see "Windows protected your PC", click **More info**, then **Run anyway**.
- **Linux:** make the AppImage executable and run it: `chmod +x Kekule.Sketch-*.AppImage`, then `./Kekule.Sketch-*.AppImage`.

Then install Open Babel (below) to work with structure files.

## Open Babel
Open Babel is needed to open, save and convert structure files. Without it, the app only reads and writes SMILES and Molfile/SDF (V2000).
Install Open Babel 3.x separately:

| System | How to install |
|---|---|
| macOS | `brew install open-babel` (with [Homebrew](https://brew.sh)) |
| Ubuntu or Debian | `sudo apt install openbabel` |
| Fedora | `sudo dnf install openbabel` |
| Windows | Run the Windows installer from the [Open Babel releases page](https://github.com/openbabel/openbabel/releases) and keep the default folder |
| Any system with conda | `conda install -c conda-forge openbabel` |

Then restart Kekule Sketch, or click **Check again** in its Open Babel panel. The app finds `obabel` on your PATH and in the usual install folders; if it still says Open Babel is not found, click **Set path** and choose the `obabel` program (`obabel.exe` on Windows).
The app runs `obabel` as a separate program, so Open Babel's GPL license applies to it, not to this app's code.

With Open Babel you get:
- **Open** any format Open Babel can read
- **Export** to every format your Open Babel build can write (SDF, MOL2, PDB, XYZ, CML, InChI, InChIKey, canonical SMILES and more)
- **Generate 3D** (`--gen3d`, plus optional MMFF94 minimization) and **Add H** on a 3D structure (`-h`)
- An MMFF94 energy line in the 3D check, if `obenergy` is installed alongside

## Run from source
    npm install
    npm start          # launch the app
    npm test           # core, 3D check, Open Babel plumbing and wedge/hash bond tests (no Electron or Open Babel needed)
    npm run dist       # build an installer for your OS (electron-builder)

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

## Keyboard shortcuts
On macOS, use Cmd in place of Ctrl. Single-key shortcuts work in the 2D view, and not while you are typing in a text box.

**Files and commands**

| Shortcut | Action |
|---|---|
| Ctrl+N | New structure |
| Ctrl+O | Open a file |
| Ctrl+S | Save as Molfile |
| Ctrl+E | Export PNG |
| Ctrl+Shift+E | Export or convert to another format |
| Ctrl+Z | Undo |
| Ctrl+Shift+Z or Ctrl+Y | Redo |
| Ctrl+L | Clean up the 2D layout |
| Ctrl+0 | Fit the structure to the window |
| Ctrl+H | Add hydrogens |
| Ctrl+3 | Generate 3D (Open Babel) |
| Ctrl+Shift+3 | Check the 3D structure |

**Tools**

| Key | Tool |
|---|---|
| M | Move atoms, or pan |
| E | Eraser |
| 1 / 2 / 3 | Single, double or triple bond |

**With the pointer over an atom**

| Key | Action |
|---|---|
| C, N, O, S, P, F, I, H | Change the element |
| L / B | Change to Cl / Br |
| + (or =) / - | Raise / lower the charge |
| Delete or Backspace | Remove the atom |

**With the pointer over a bond**

| Key | Action |
|---|---|
| 1 / 2 / 3 | Set the bond order (clears any wedge or hash) |
| W | Make a single bond (or a hashed bond) a wedge. To flip a wedge, click it with the Wedge tool |
| Delete or Backspace | Remove the bond |

**Mouse**

| Action | 2D view | 3D view |
|---|---|---|
| Scroll wheel | Zoom at the pointer | Zoom |
| Right-drag or middle-drag | Pan | |
| Drag with the Move tool | Move an atom, or pan from empty space | |
| Drag | Draw with the current tool | Rotate |

## Limits
Binary output formats are not supported. Wedge and hashed bonds are drawn and saved, but there is no E/Z or R/S perception, no query atoms/R-groups, no reaction arrows, no selection box.
Aromatic rings are stored in Kekule form. Layout of large fused or bridged systems is approximate.

## Benchmarks
Kekule Sketch's chemistry code was tested on 4,991 structures from the public-domain NCI Open Database, with [RDKit](https://www.rdkit.org) as the reference. Full results and method: [bench/RESULTS.md](bench/RESULTS.md) and [bench/README.md](bench/README.md).

| Measure | Result |
|---|---|
| Structures read (the rest contain unsupported metals) | 97.9% |
| Formula and charge agree with RDKit | 100% |
| Molecular weight within 0.1 g/mol of RDKit | 100% |
| SMILES and Molfile written, read back by RDKit as the same structure | 100% and >99.9% |
| 2D layout, median time per molecule | 2.7 ms |
| 3D check catches a stretched bond or overlapping atoms | 99.7% and 100% |

2D layouts have more atom clashes and bond crossings than RDKit's (7% and 13% of molecules, against under 1%), mostly in crowded ring systems. To run the benchmark yourself (needs Python with RDKit, and Open Babel for the 3D part):

```bash
npm run bench
```

## FAQ

**macOS says "Apple could not verify "Kekule Sketch" is free of malware that may harm your Mac or compromise your privacy".**
The app is not notarized by Apple, which needs a paid Apple developer account. Click **Done** (not Move to Trash). Then go to **System Settings → Privacy & Security**, scroll down to *"Kekule Sketch" was blocked to protect your Mac*, click **Open Anyway**, enter your password and click **Open Anyway** again. You only need to do this once. On recent macOS versions, right-click → Open no longer works for this. You can also run the `xattr` command in the next answer instead.

**macOS says "Kekule Sketch is damaged and can't be opened".**
Versions 1.0.2 and earlier were not signed at all, which macOS reports this way. Download the latest version, or move the app to Applications and run this in Terminal, then open it again:

    xattr -dr com.apple.quarantine "/Applications/Kekule Sketch.app"

**Windows says "Windows protected your PC".**
The installer is not code-signed. Click **More info**, then **Run anyway**.

**How do I run the Linux AppImage?**
Make it executable, then run it: `chmod +x Kekule.Sketch-*.AppImage`, then `./Kekule.Sketch-*.AppImage`. If it does not start because FUSE is missing, run it with `--appimage-extract-and-run`.

**Is there a build for Intel Macs?**
Yes, from version 1.0.3: download the file ending in `-x64.dmg`. For 1.0.2 and earlier, run the app from source (see [Run from source](#run-from-source)).

**Do I need Open Babel?**
Yes, to work with structure files: Open Babel opens, saves and converts every format other than SMILES and Molfile/SDF (V2000), and it powers **Generate 3D**. Drawing, formula and mass, valence warnings, hydrogens, PNG export and the 3D check work without it. See [Open Babel](#open-babel) for how to install it.

**Open Babel is installed, but the app says it is not found.**
The app looks for `obabel` on your PATH and in `/opt/homebrew/bin`, `/usr/local/bin`, `/usr/bin`, `/opt/local/bin` and `/snap/bin`. On Windows it also checks `C:\Program Files\OpenBabel-3.1.1`. If yours is elsewhere, click **Set path** in the Open Babel panel and choose the `obabel` program (`obabel.exe` on Windows). The app remembers it.

**Which file formats can I open and save?**
Without Open Babel: SMILES and Molfile/SDF (V2000), plus PNG export. With Open Babel: any text format your Open Babel build can read or write, such as MOL2, PDB, XYZ, CML and InChI. Binary formats are not supported.

**My SDF file has several molecules, but only one appears.**
The app opens the first molecule in an SDF file.

**Why are aromatic rings drawn with alternating double bonds?**
Rings are stored and drawn in Kekulé form. Aromatic SMILES such as `c1ccccc1` are converted to alternating single and double bonds when they are loaded.

**Does the app assign R/S or E/Z?**
No. You can draw wedge and hashed bonds, and they are saved in Molfiles, but the app does not work out stereo labels from them.

**Why does Generate 3D give slightly different results each time?**
Open Babel builds the 3D structure with some randomness, so coordinates and the MMFF94 energy can differ a little between runs.

**The 3D check passed. Does that mean the structure is correct?**
Not necessarily. The check catches common problems such as overlapping atoms, odd bond lengths and angles, and missing hydrogens, using rule-of-thumb limits. It is not a force-field or quantum-chemistry validation.

**Is this related to Kekule.js?**
No. Kekule Sketch is a separate project, and all of its chemistry code is written from scratch.

**How do I report a bug or ask for a feature?**
Open an [issue](https://github.com/sachinmitwpu/kekule-sketch/issues/new/choose). For security problems, see [SECURITY.md](SECURITY.md) instead.

## Changelog
- **1.0.4** (December 2026)
  - Molfile export keeps the hydrogen count of radicals and other unusual bracket atoms, such as `[I]` in `Cl[I]Cl`, by writing the valence field; Molfile import reads it
  - 3D check: sulfones and sulfonic acids (`S(=O)(=O)`) are no longer reported as bad angles; any atom with four partners is treated as tetrahedral
  - Benchmark against RDKit on 4,991 NCI structures (`npm run bench`), with results in `bench/RESULTS.md`
  - Citation metadata (`CITATION.cff`, `.zenodo.json`) for a DOI from Zenodo
- **1.0.3** (December 2026)
  - macOS apps are ad-hoc signed, so macOS no longer reports them as damaged; it asks you to confirm the first launch instead
  - Builds for Intel Macs (`x64`), alongside Apple silicon (`arm64`)
  - README: install steps for the app and for Open Babel, a full keyboard shortcuts list, an FAQ and screenshots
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

## Citing
If you use Kekule Sketch in research, please cite it. GitHub's **Cite this repository** button (on the right of the repository page) gives APA and BibTeX from [CITATION.cff](CITATION.cff).

## License
MIT, see [LICENSE](LICENSE). Open Babel, if you install it, is a separate program under the GPL.
