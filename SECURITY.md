# Security Policy

## Supported versions

Security fixes go into the latest release only. Please update to the newest version from the
[releases page](https://github.com/sachinmitwpu/kekule-sketch/releases) before reporting.

| Version | Supported |
|---|---|
| 1.0.x (latest) | Yes |
| Older | No |

## Reporting a vulnerability

**Please do not report security problems in a public issue, pull request or discussion.**

Report them privately through GitHub instead:

1. Open the [Security tab](https://github.com/sachinmitwpu/kekule-sketch/security) of this repository.
2. Click **Report a vulnerability**.
3. Fill in the form. Only you and the maintainer can see it.

Please include:

- what the problem is and what an attacker could do with it
- the version and operating system you tested on, and your Open Babel version if it is involved
- steps to reproduce, and any file that triggers it (for example a crafted Molfile or SDF), attached to the report
- any fix you have in mind

The maintainer will confirm receipt, keep you updated while a fix is prepared, and credit you in the release notes
unless you prefer not to be named. Please give us a reasonable time to release a fix before you disclose the problem
publicly.

## Scope

Kekule Sketch is a desktop app that opens structure files and can run the separate Open Babel program.
Examples of problems we want to hear about:

- a structure file (SMILES, Molfile, SDF or any format opened through Open Babel) that makes the app run code,
  read or write files it should not, or escape the Electron sandbox
- a way for page content to reach Node.js or Electron APIs that the preload bridge (`src/preload.js`) does not expose
- a way to make the app run a program other than the Open Babel path the user chose, or to pass it unintended arguments
- temporary files used for Open Babel conversions being readable or writable by other users

Out of scope:

- bugs in Open Babel itself: please report them to the [Open Babel project](https://github.com/openbabel/openbabel)
- bugs in Electron or Chromium: please report them to [Electron](https://github.com/electron/electron/security)
  (we will update to a fixed version once it is released)
- the app running the `obabel` program that the user selected with **Set path**, which is how the feature is meant to work
- wrong chemistry results that are not a security problem: please use the **Wrong chemistry result** issue form instead
