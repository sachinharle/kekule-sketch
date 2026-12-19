/* Main-process front end for RDKit: runs src/rdkitCore.js in a worker thread so long jobs (3D generation of a
   large molecule) do not block the app, and falls back to running it in this process if a worker cannot start. */
'use strict';
const path = require('path');

let worker = null, nextId = 1, failed = false, workerOk = false;
const pending = new Map();

function startWorker() {
  if (worker || failed) return worker;
  try {
    const { Worker } = require('worker_threads');
    worker = new Worker(path.join(__dirname, 'rdkitWorker.js'));
    worker.on('message', ({ id, result, error }) => {
      workerOk = true;
      const p = pending.get(id); if (!p) return; pending.delete(id);
      if (!pending.size && worker) worker.unref(); // idle: do not keep the process alive
      if (error) p.reject(new Error(error)); else p.resolve(result);
    });
    const die = (e) => {
      const list = [...pending.values()]; pending.clear(); worker = null;
      if (!workerOk) {
        // The worker never ran (for example, worker threads unavailable): run the requests in this process
        failed = true;
        for (const p of list) Promise.resolve().then(() => require('./rdkitCore')[p.op](...p.args)).then(p.resolve, p.reject);
      } else {
        for (const p of list) p.reject(e instanceof Error ? e : new Error('RDKit worker stopped'));
      }
    };
    worker.on('error', die);
    worker.on('exit', (code) => { if (code) die(new Error('RDKit worker stopped (' + code + ')')); });
    worker.unref();
  } catch (e) {
    failed = true; worker = null;
  }
  return worker;
}

function call(op, ...args) {
  const w = startWorker();
  if (!w) return require('./rdkitCore')[op](...args);
  return new Promise((resolve, reject) => {
    const id = nextId++;
    pending.set(id, { resolve, reject, op, args });
    w.ref(); // busy: keep the process alive until the reply arrives
    w.postMessage({ id, op, args });
  });
}

module.exports = {
  status: () => call('status'),
  convert: (req) => call('convert', req),
  gen3d: (molblock, opts) => call('gen3d', molblock, opts),
  addHs3d: (molblock) => call('addHs3d', molblock),
  energy: (molblock) => call('energy', molblock),
};
