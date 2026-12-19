# Contributing to Kekule Sketch

Thanks for your interest in improving Kekule Sketch. Bug reports, chemistry corrections, tests and code are all welcome.

Everyone taking part in this project is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Reporting bugs and asking for features

Open an issue at https://github.com/sachinmitwpu/kekule-sketch/issues/new/choose and pick a form: **Bug report**, **Wrong chemistry result** or **Feature request**. For a bug, please include:

- what you did, what you expected, and what happened instead
- the molecule involved, as SMILES or an attached Molfile, if it is about a structure
- your OS, the app version (see the Changelog in the README) and, if relevant, your Open Babel version (`obabel -V`)

For wrong chemistry (a formula, mass, valence warning, SMILES or 3D check result), say what the correct answer is and where it comes from.

Please do not report security problems in a public issue. See [SECURITY.md](SECURITY.md) for how to report them privately.

## Setting up

You need Node.js 22 or later.

    git clone https://github.com/sachinmitwpu/kekule-sketch.git
    cd kekule-sketch
    npm install
    npm start      # run the app
    npm test       # run the tests

To use the app with structure files in other formats, install Open Babel (see the README). The tests use a fake `obabel` script in `tests/`, so you do not need Open Babel to run them, and they also pass if you have it installed.

## Where things are

| File | What it holds |
|---|---|
| `src/chem.js` | Molecule model, valence rules, formula and mass, SMILES and Molfile I/O, 2D layout, hydrogens |
| `src/chem3d.js` | The built-in 3D check |
| `src/wedgeBonds.js` | Wedge and hashed bond rules, as pure functions |
| `src/babel.js` | Finding and running the `obabel` program |
| `src/renderer.js`, `src/index.html` | The editor UI and canvas |
| `src/main.js`, `src/preload.js` | Electron main process and preload bridge |
| `test.js`, `test3d.js`, `testbabel.js`, `src/testwedge.js` | Tests, run by `npm test` |

## Rules for code

**Write the chemistry yourself.** All chemistry code in this project is original and written from scratch, and it contains no code from any other editor or toolkit. Please keep it that way:

- Do not copy or translate code from other chemistry software (RDKit, Open Babel, CDK, Indigo, Kekule.js, ChemDoodle, Ketcher and so on), whatever its license.
- Published standards, papers and textbook rules (such as the Molfile format, SMILES rules or covalent radii) are fine to implement. Mention the source in a comment or in your pull request.
- If you are not sure whether something counts, ask in the issue or pull request first.

**Keep Open Babel a separate program.** The app runs `obabel` as its own process, so Open Babel's GPL license does not apply to this code. Do not bundle Open Babel, link to its libraries, or copy its code into the app.

**Keep chemistry logic testable without Electron.** Put chemistry rules in plain functions in `src/` that run under Node with no browser or Electron objects, the way `src/wedgeBonds.js` does. Keep UI code in `src/renderer.js`.

**No new runtime dependencies without discussion.** The app currently has none. Open an issue first if you think one is needed.

Match the style of the file you are editing. There is no linter or formatter set up.

## Tests

Run `npm test` before you open a pull request. It must pass with no Electron and no Open Babel installed.

- Add or update a test for any chemistry change. The cases in `test.js` are a table of SMILES with the expected formula and mass, so adding a molecule there is often enough.
- A test must fail with a non-zero exit code when a check fails. Use Node's built-in `assert`, as the existing tests do. A test that only prints results does not catch anything in CI.
- GitHub Actions runs `npm test` on Node 22 and 24 for every pull request. A pull request needs a green run before it is merged.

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
4. The **Release** workflow runs the tests, builds the macOS, Windows and Linux installers, and attaches them to a **draft** release.
5. Check the draft on the releases page and publish it.

The tag must match the `package.json` version, or the workflow stops before building.

### Signing and notarizing macOS builds

Without any setup, the macOS apps are ad-hoc signed, and macOS asks users to confirm the first launch in **Privacy & Security**. To remove that prompt, sign the apps with an Apple Developer ID and notarize them. The Release workflow does this automatically once these repository secrets are set (**Settings → Secrets and variables → Actions**):

| Secret | Value |
|---|---|
| `MAC_CERT_P12_BASE64` | A "Developer ID Application" certificate exported as `.p12`, base64-encoded: `base64 -i cert.p12 \| pbcopy` on macOS, or `base64 -w0 cert.p12` on Linux |
| `MAC_CERT_PASSWORD` | The password you set when exporting the `.p12` |
| `APPLE_ID` | The Apple ID email of your Apple Developer account |
| `APPLE_APP_SPECIFIC_PASSWORD` | An app-specific password from account.apple.com (**Sign-In and Security → App-Specific Passwords**) |
| `APPLE_TEAM_ID` | Your Team ID, shown under **Membership** in your Apple Developer account |

You need a paid Apple Developer Program membership to create the certificate. With only the two `MAC_CERT_*` secrets, the apps are signed but not notarized, and the workflow shows a warning. With all five, the workflow signs, notarizes and staples the apps, then checks that macOS's Gatekeeper accepts them. The build log shows which mode was used (`macOS signing: adhoc`, `developer-id` or `notarized`).

The signing choice is made in `electron-builder.config.js`. Build installers locally with `npm run dist`, which uses the same file. Windows and Linux builds are not signed.

## License

Kekule Sketch is under the MIT License. By contributing, you agree that your contribution is licensed under the same terms (see [LICENSE](LICENSE)).
