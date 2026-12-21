'use strict';
// Interface tests: start the real app in Electron and use it the way a person would,
// with the mouse, the keyboard and the buttons, then check what the app shows and saves.
//
// Run with `npm run test:ui`. Needs `npm install` (for Electron and Playwright) and a
// display; on Linux without one, run `xvfb-run -a npm run test:ui`.
// File dialogs are replaced with fixed paths in a temporary folder, so nothing waits for
// a person and no files are written outside it.
const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { _electron } = require('playwright');

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'kekule-ui-'));
let app, page, passed = 0, failed = 0;

async function test(name, fn) {
  try { await fn(); passed++; console.log(`  ok  ${name}`); }
  catch (e) { failed++; console.log(`  FAIL  ${name}\n        ${String(e.message).split('\n').join('\n        ')}`); }
}

// ---------- helpers ----------
const text = (sel) => page.locator(sel).textContent();
const formula = () => text('#formula');
const counts = () => text('#counts');
const smiles = () => page.inputValue('#smiles');

// Point on the canvas, in pixels from its top left corner
async function at(x, y) { const b = await page.locator('#cv').boundingBox(); return { x: b.x + x, y: b.y + y }; }
async function click(x, y) { const p = await at(x, y); await page.mouse.click(p.x, p.y); }
async function drag(x1, y1, x2, y2) {
  const a = await at(x1, y1), b = await at(x2, y2);
  await page.mouse.move(a.x, a.y); await page.mouse.down();
  await page.mouse.move((a.x + b.x) / 2, (a.y + b.y) / 2, { steps: 4 }); await page.mouse.move(b.x, b.y, { steps: 4 });
  await page.mouse.up();
}
async function hover(x, y) { const p = await at(x, y); await page.mouse.move(p.x - 3, p.y - 3); await page.mouse.move(p.x, p.y); }
const tool = (title) => page.click(`#tools button[title="${title}"]`);
const cmd = (name) => page.click(`#bar [data-cmd="${name}"]`);

// Start from an empty canvas in the 2D view
async function reset() {
  await page.click('#mode2d');
  if ((await counts()) !== '-') { page.once('dialog', (d) => d.accept()); await cmd('new'); }
  await page.waitForFunction(() => document.getElementById('counts').textContent === '-');
  await tool('Single bond (1)');
}
async function loadSmiles(s) { await page.fill('#smiles', s); await page.press('#smiles', 'Enter'); }

// Replace the main process's file dialogs with fixed answers
async function saveDialogReturns(file) {
  await app.evaluate(({ dialog }, f) => { dialog.showSaveDialog = async () => ({ canceled: false, filePath: f }); }, file);
}
async function openDialogReturns(file) {
  await app.evaluate(({ dialog }, f) => { dialog.showOpenDialog = async () => ({ canceled: false, filePaths: [f] }); }, file);
}
async function waitForFile(file) {
  for (let i = 0; i < 100 && !fs.existsSync(file); i++) await page.waitForTimeout(100);
  assert.ok(fs.existsSync(file), `${path.basename(file)} was not written`);
  return fs.readFileSync(file);
}

// Bond length on screen at the default zoom: 1.5 units x 27 px
const BOND = 40.5;

(async () => {
  console.log('interface (Electron)');
  app = await _electron.launch({
    args: [...(process.platform === 'linux' ? ['--no-sandbox'] : []), path.join(__dirname)],
    env: { ...process.env, ELECTRON_ENABLE_LOGGING: '0' },
  });
  page = await app.firstWindow();
  await page.waitForSelector('#rdkStatus.ok, #rdkStatus.bad', { timeout: 60000 });
  await page.setViewportSize({ width: 1200, height: 780 }).catch(() => {});

  await test('the window opens with the title, the tool palette and RDKit running', async () => {
    assert.strictEqual(await page.title(), 'Kekule Sketch');
    assert.match(await text('#rdkStatus'), /^RDKit .+ \(built in\)$/);
    assert.ok(await page.locator('#tools button').count() >= 20);
    assert.strictEqual(await page.getAttribute('#tools button[title="Single bond (1)"]', 'aria-pressed'), 'true');
    assert.strictEqual(await formula(), '-');
    assert.ok(await page.isVisible('#hint'), 'the empty-canvas hint is shown');
  });

  await test('clicking an empty canvas adds a carbon atom', async () => {
    await reset();
    await click(300, 300);
    assert.strictEqual(await formula(), 'CH4');
    assert.strictEqual(await counts(), '1 / 0');
    assert.ok(!(await page.isVisible('#hint')), 'the hint is hidden once something is drawn');
  });

  await test('dragging from an atom draws a bond to a new atom', async () => {
    await reset();
    await click(300, 300);
    await drag(300, 300, 360, 300);
    assert.strictEqual(await formula(), 'C2H6');
    assert.strictEqual(await counts(), '2 / 1');
    assert.strictEqual(await smiles(), 'CC');
  });

  await test('clicking a bond with the double bond tool makes it double', async () => {
    await reset();
    await click(300, 300); await drag(300, 300, 360, 300);
    await tool('Double bond (2)');
    await click(300 + BOND / 2, 300);
    assert.strictEqual(await formula(), 'C2H4');
    assert.strictEqual(await smiles(), 'C=C');
  });

  await test('hovering an atom and pressing O makes it oxygen', async () => {
    await reset();
    await click(300, 300); await drag(300, 300, 360, 300);
    await hover(300 + BOND, 300);
    await page.keyboard.press('o');
    assert.strictEqual(await formula(), 'CH4O');
    assert.match(await smiles(), /^(CO|OC)$/);
  });

  await test('the N atom tool changes an atom it clicks', async () => {
    await reset();
    await click(300, 300);
    await tool('Atom N');
    await click(300, 300);
    assert.strictEqual(await formula(), 'H3N');
  });

  await test('the charge tool adds a positive charge', async () => {
    await reset();
    await loadSmiles('N');
    await tool('Increase charge (+)');
    const cv = await page.locator('#cv').boundingBox();
    await click(cv.width / 2, cv.height / 2); // the single atom is centred by Fit
    assert.strictEqual(await text('#charge'), '+1');
    assert.strictEqual(await formula(), 'H4N+');
  });

  await test('the benzene ring tool draws benzene', async () => {
    await reset();
    await tool('Benzene ring');
    await click(300, 300);
    assert.strictEqual(await formula(), 'C6H6');
    assert.strictEqual(await counts(), '6 / 6');
  });

  await test('the eraser removes an atom and its bonds', async () => {
    await reset();
    await click(300, 300); await drag(300, 300, 360, 300); await drag(300 + BOND, 300, 400, 260);
    assert.strictEqual(await formula(), 'C3H8');
    await tool('Eraser (E)');
    await click(300, 300);
    assert.strictEqual(await formula(), 'C2H6');
    assert.strictEqual(await counts(), '2 / 1');
  });

  await test('Undo and Redo step back and forward through edits', async () => {
    await reset();
    await click(300, 300); await drag(300, 300, 360, 300);
    assert.strictEqual(await formula(), 'C2H6');
    await cmd('undo');
    assert.strictEqual(await formula(), 'CH4');
    await cmd('undo');
    assert.strictEqual(await formula(), '-');
    await cmd('redo'); await cmd('redo');
    assert.strictEqual(await formula(), 'C2H6');
    assert.ok(await page.isDisabled('#redo'), 'Redo is disabled at the latest edit');
  });

  await test('Ctrl+Z (Cmd+Z on macOS) on the canvas undoes the last edit', async () => {
    await reset();
    await click(300, 300); await drag(300, 300, 360, 300);
    await page.locator('#cv').focus().catch(() => {});
    await page.keyboard.press('ControlOrMeta+z');
    assert.strictEqual(await formula(), 'CH4');
  });

  await test('typing a SMILES and pressing Enter loads it', async () => {
    await reset();
    await loadSmiles('CC(=O)Oc1ccccc1C(=O)O');
    assert.strictEqual(await formula(), 'C9H8O4');
    assert.strictEqual(await text('#mw'), '180.159 g/mol');
    assert.strictEqual(await counts(), '13 / 13');
    assert.strictEqual(await text('#err'), '');
  });

  await test('an invalid SMILES shows an error and keeps the drawing', async () => {
    await reset();
    await loadSmiles('CCO');
    await loadSmiles('C1CC(');
    assert.notStrictEqual(await text('#err'), '');
    assert.strictEqual(await formula(), 'C2H6O');
  });

  await test('Add H and Remove H add and remove explicit hydrogens', async () => {
    await reset();
    await loadSmiles('CO');
    await cmd('addh');
    assert.strictEqual(await counts(), '6 / 5');
    assert.strictEqual(await formula(), 'CH4O');
    await cmd('removeh');
    assert.strictEqual(await counts(), '2 / 1');
  });

  await test('the Molfile box shows the drawing and Load reads an edited Molfile', async () => {
    await reset();
    await loadSmiles('CCN');
    const mol = await page.inputValue('#molfile');
    assert.match(mol, /V2000/);
    await reset();
    await page.fill('#molfile', mol);
    await page.click('#loadMol');
    assert.strictEqual(await formula(), 'C2H7N');
  });

  await test('Save writes a Molfile that has the drawn structure', async () => {
    await reset();
    await loadSmiles('CCO');
    const file = path.join(tmp, 'saved.mol');
    await saveDialogReturns(file);
    await cmd('save');
    const out = (await waitForFile(file)).toString();
    assert.match(out, /V2000/);
    assert.match(out, /M {2}END/);
    const atoms = out.split('\n').slice(4, 7).map((l) => l.slice(31, 34).trim()).sort();
    assert.deepStrictEqual(atoms, ['C', 'C', 'O']);
    await page.waitForFunction(() => document.getElementById('status').textContent === 'Saved');
  });

  await test('Open reads a Molfile from disk', async () => {
    await reset();
    const file = path.join(tmp, 'saved.mol'); // written by the previous test
    assert.ok(fs.existsSync(file));
    await openDialogReturns(file);
    await cmd('open');
    await page.waitForFunction(() => document.getElementById('formula').textContent !== '-');
    assert.strictEqual(await formula(), 'C2H6O');
  });

  await test('Open reads a PDB file through RDKit', async () => {
    await reset();
    const pdb = path.join(tmp, 'water.pdb');
    fs.writeFileSync(pdb, [
      'HETATM    1  O   HOH A   1       0.000   0.000   0.000  1.00  0.00           O',
      'HETATM    2  H1  HOH A   1       0.957   0.000   0.000  1.00  0.00           H',
      'HETATM    3  H2  HOH A   1      -0.240   0.927   0.000  1.00  0.00           H',
      'CONECT    1    2    3', 'END', ''].join('\n'));
    await openDialogReturns(pdb);
    await cmd('open');
    await page.waitForFunction(() => document.getElementById('formula').textContent !== '-');
    assert.strictEqual(await formula(), 'H2O');
  });

  await test('Export to SMILES writes the SMILES string', async () => {
    await reset();
    await loadSmiles('c1ccncc1');
    await page.selectOption('#fmt', 'smi');
    const file = path.join(tmp, 'out.smi');
    await saveDialogReturns(file);
    await page.click('#exportBtn');
    assert.strictEqual((await waitForFile(file)).toString(), 'C1=CC=NC=C1\n');
  });

  await test('Export through RDKit writes an InChI', async () => {
    await reset();
    await loadSmiles('CCO');
    await page.selectOption('#fmt', 'inchi');
    const file = path.join(tmp, 'out.inchi');
    await saveDialogReturns(file);
    await page.click('#exportBtn');
    assert.match((await waitForFile(file)).toString(), /^InChI=1S\/C2H6O\/c1-2-3\/h3H,2H2,1H3/);
  });

  await test('Export PNG writes a PNG image', async () => {
    await reset();
    await loadSmiles('c1ccccc1O');
    const file = path.join(tmp, 'phenol.png');
    await saveDialogReturns(file);
    await cmd('png');
    const png = await waitForFile(file);
    assert.strictEqual(png.subarray(0, 8).toString('hex'), '89504e470d0a1a0a');
    assert.ok(png.length > 1000, 'the image is not empty');
  });

  await test('Generate 3D switches to the 3D view and the 3D check passes', async () => {
    await reset();
    await loadSmiles('CCO');
    await cmd('gen3d');
    await page.waitForFunction(() => /^Passed\.|error|warning/.test(document.getElementById('checkSummary').textContent), null, { timeout: 60000 });
    assert.strictEqual(await page.getAttribute('#mode3d', 'aria-pressed'), 'true');
    assert.strictEqual(await text('#checkSummary'), 'Passed.');
    assert.match(await text('#rdkMsg'), /3D structure generated with RDKit ETKDG \(9 atoms, minimized with MMFF94/);
    assert.match(await text('#checks'), /MMFF94 energy: -?\d+\.\d\d kcal\/mol/);
    assert.ok(await page.isDisabled('#tools button[title="Single bond (1)"]'), 'drawing tools are off in 3D');
    await page.click('#mode2d');
    assert.strictEqual(await page.getAttribute('#mode2d', 'aria-pressed'), 'true');
    assert.strictEqual(await formula(), 'C2H6O');
  });

  await test('New asks first, and clears the canvas only when confirmed', async () => {
    await reset();
    await loadSmiles('CCO');
    page.once('dialog', (d) => d.dismiss());
    await cmd('new');
    assert.strictEqual(await formula(), 'C2H6O', 'Cancel keeps the drawing');
    page.once('dialog', (d) => d.accept());
    await cmd('new');
    assert.strictEqual(await formula(), '-');
  });

  await app.close();
  fs.rmSync(tmp, { recursive: true, force: true });
  console.log(`\n${passed} interface tests passed${failed ? `, ${failed} failed` : ''}`);
  process.exit(failed ? 1 : 0);
})().catch(async (e) => {
  console.error(e);
  if (app) await app.close().catch(() => {});
  process.exit(1);
});
