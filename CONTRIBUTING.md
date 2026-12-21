# Contributing to Kekule Sketch

Thanks for your interest in improving Kekule Sketch. Bug reports, chemistry corrections, tests and code are all welcome.

Everyone taking part in this project is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Reporting bugs and asking for features

Open an issue at https://github.com/sachinharle/kekule-sketch/issues/new/choose and pick a form: **Bug report**, **Wrong chemistry result** or **Feature request**. For a bug, please include:

- what you did, what you expected, and what happened instead
- the molecule involved, as SMILES or an attached Molfile, if it is about a structure
- your OS and the app version (see the Changelog in the README)

For wrong chemistry (a formula, mass, valence warning, SMILES or 3D check result), say what the correct answer is and where it comes from.

Please do not report security problems in a public issue. See [SECURITY.md](SECURITY.md) for how to report them privately.

## Setting up

You need Node.js 22 or later.

    git clone https://github.com/sachinharle/kekule-sketch.git
    cd kekule-sketch
    npm install
    npm start      # run the app
    npm test       # run the tests

File conversion and 3D come from RDKit, which is in the repository as WebAssembly (`src/vendor/rdkit/`), so there is nothing else to install.

## Where things are

| File | What it holds |
|---|---|
| `src/chem.js` | Molecule model, valence rules, formula and mass, SMILES and Molfile I/O, 2D layout, hydrogens |
| `src/chem3d.js` | The built-in 3D check |
| `src/wedgeBonds.js` | Wedge and hashed bond rules, as pure functions |
| `src/rdkitCore.js` | File formats, Generate 3D, hydrogens in 3D and energies, through the bundled RDKit |
| `src/rdkit.js`, `src/rdkitWorker.js` | Run `rdkitCore.js` in a worker thread for the app |
| `src/vendor/rdkit/` | RDKit built as WebAssembly. Do not edit: rebuild it with `tools/rdkit-wasm/build.sh` |
| `tools/rdkit-wasm/` | The RDKit build script and `kekule_rdkit.cpp`, the C++ that adds 3D, force fields and file formats to RDKit's JavaScript build |
| `bench/` | The benchmark (`npm run bench`) |
| `src/renderer.js`, `src/index.html` | The editor UI and canvas |
| `src/main.js`, `src/preload.js` | Electron main process and preload bridge |
| `test.js`, `test3d.js`, `testrdkit.js`, `src/testwedge.js` | Tests, run by `npm test` |
| `testui.js` | Interface tests, run by `npm run test:ui`: they start the app in Electron and use it with the mouse and keyboard |

## Rules for code

**Write the chemistry yourself.** The app's own chemistry code (`src/chem.js`, `src/chem3d.js`, `src/wedgeBonds.js` and the editor) is original and written from scratch, with no code from any other editor or toolkit. Please keep it that way:

- Do not copy or translate code from other chemistry software (RDKit, Open Babel, CDK, Indigo, Kekule.js, ChemDoodle, Ketcher and so on) into that code, whatever its license.
- RDKit itself is used as a library, unchanged, from its official source. Kekule Sketch's additions to it live in `tools/rdkit-wasm/kekule_rdkit.cpp` and only call RDKit's own functions.
- Published standards, papers and textbook rules (such as the Molfile format, SMILES rules or covalent radii) are fine to implement. Mention the source in a comment or in your pull request.
- If you are not sure whether something counts, ask in the issue or pull request first.

**Only permissive licences in the app.** Everything the app ships must allow free redistribution in an MIT-licensed app. RDKit and the libraries built into it are BSD, MIT, Boost or zlib licensed (see `src/vendor/rdkit/THIRD-PARTY-NOTICES.txt`). Do not add GPL code such as Open Babel.

**Rebuild RDKit, don't edit it.** To change what the app gets from RDKit, edit `tools/rdkit-wasm/kekule_rdkit.cpp` or `build.sh`, run `tools/rdkit-wasm/build.sh`, and commit the new files in `src/vendor/rdkit/` with their `BUILD-INFO.txt`. The **RDKit WebAssembly** workflow rebuilds it on GitHub and checks the result matches what is committed.

**Keep chemistry logic testable without Electron.** Put chemistry rules in plain functions in `src/` that run under Node with no browser or Electron objects, the way `src/wedgeBonds.js` does. Keep UI code in `src/renderer.js`.

**No new runtime dependencies without discussion.** Apart from the bundled RDKit, the app has none. Open an issue first if you think one is needed.

Match the style of the file you are editing. There is no linter or formatter set up.

## Tests

Run `npm test` before you open a pull request. It must pass without Electron installed.

- Add or update a test for any chemistry change. The cases in `test.js` are a table of SMILES with the expected formula and mass, so adding a molecule there is often enough.
- A test must fail with a non-zero exit code when a check fails. Use Node's built-in `assert`, as the existing tests do. A test that only prints results does not catch anything in CI.
- For a change to the editor (`src/renderer.js`, `src/index.html`, `src/main.js`, `src/preload.js`), also run `npm run test:ui` and add a test to `testui.js` for what you changed. These tests need `npm install` (for Electron and Playwright) and a display; on Linux without one, run `xvfb-run -a npm run test:ui`. They draw on the canvas, press keys and click buttons, then check the formula, SMILES, Molfile and saved files. File dialogs are replaced with fixed paths, so the tests never wait for a person.
- GitHub Actions runs `npm test` on Node 22 and 24, and the interface tests on Linux, macOS and Windows, for every pull request. A pull request needs a green run before it is merged.

## Pull requests

1. Fork the repository and create a branch from `main`.
2. Keep each pull request to one change. Small pull requests are reviewed faster.
3. Describe what changed and why. For a UI change, add a screenshot.
4. For a change users will notice, add a line under a new version at the top of the **Changelog** section in `README.md`. If the change affects a documented feature, shortcut or limit, update that section of the README too.
5. Make sure `npm test` passes.

## Making a release (maintainers)

1. Update `version` in `package.json` (and `package-lock.json`, for example with `npm version 1.0.2 --no-git-tag-version`).
2. Add the new version to the **Changelog** in `README.md`. That entry becomes the release notes.
3. Commit to `main`, then tag and push: `git tag v1.0.2 && git push origin v1.0.2`.
4. The **Release** workflow runs the tests, builds the macOS, Windows and Linux installers, and publishes the release with all of them attached, marked as the latest release. There is nothing to publish by hand.
   - Nothing is published if a test or a build fails. Fix the problem on `main`, then move the tag to the fixed commit (`git tag -f v1.0.2 && git push -f origin v1.0.2`) and the workflow runs again.
   - The release notes are this version's **Changelog** entry plus a **Cite** section with the DOI for all versions. Check them on the release page; editing a published release is safe.
5. Do not create a release for the tag yourself (**Draft a new release**, or the tag's page). The workflow publishes exactly one release per tag. Zenodo archives every published release and gives it a new DOI, so a second release for the same tag makes a duplicate Zenodo record, which only Zenodo support can delete.
6. Once Zenodo has archived the release (usually within minutes), find the new version's DOI on the Zenodo record. Then, in a follow-up commit to `main`, update the `doi`, the version's `identifiers` entry, `version` and `date-released` in `CITATION.cff`, and the version DOI and example citation under **Citing** in `README.md`. You can also replace the release notes' **Cite** section with the new version's DOI and citation.

If a release goes wrong:

- **A release has missing or broken installers.** Re-run the tag's **Release** workflow run (Actions → Release → the run for the tag → **Re-run all jobs**). If the tag already has a release, the workflow only replaces its files: it does not publish it again, so Zenodo makes no new record.
- **Pasted release notes lost their formatting.** Paste the Markdown source, not text copied from a rendered page: section headings start with `## `, list items with `- `, and the download table uses `|`.

The tag must match the `package.json` version, or the workflow stops before building. The macOS apps are ad-hoc signed, which is free, so macOS asks users to confirm the first launch once; the Windows and Linux installers are not signed. There is no paid Apple or Windows signing.

## License

Kekule Sketch is under the MIT License. By contributing, you agree that your contribution is licensed under the same terms (see [LICENSE](LICENSE)).
