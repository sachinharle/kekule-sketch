// electron-builder settings: everything from the "build" key in package.json, plus macOS
// signing, which is chosen when the build runs:
//   - CSC_LINK set (a Developer ID Application certificate): sign with it, with the hardened
//     runtime, and notarize with Apple if APPLE_ID, APPLE_APP_SPECIFIC_PASSWORD and
//     APPLE_TEAM_ID are set too.
//   - otherwise: ad-hoc signing, so macOS asks once at first launch instead of calling the
//     app damaged.
// Build with `npm run dist`, which passes this file to electron-builder.
const base = require('./package.json').build;

const env = (name) => (process.env[name] || '').trim() !== '';
const signed = env('CSC_LINK');
const notarize = signed && env('APPLE_ID') && env('APPLE_APP_SPECIFIC_PASSWORD') && env('APPLE_TEAM_ID');

const macSigning = signed
  ? { hardenedRuntime: true, notarize }          // identity comes from the CSC_LINK certificate
  : { identity: '-', hardenedRuntime: false, notarize: false };

module.exports = { ...base, mac: { ...base.mac, ...macSigning } };
