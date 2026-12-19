/* Worker thread that runs RDKit (WebAssembly, bundled in src/vendor/rdkit) for the main process.
   Requests: { id, op, args }. Replies: { id, result } or { id, error }. */
'use strict';
const { parentPort } = require('worker_threads');
const R = require('./rdkitCore');

parentPort.on('message', async ({ id, op, args }) => {
  try {
    const result = await R[op](...(args || []));
    parentPort.postMessage({ id, result });
  } catch (e) {
    parentPort.postMessage({ id, error: String((e && e.message) || e) });
  }
});
