const { app, BrowserWindow, Menu, dialog, ipcMain } = require('electron');
const fs = require('fs');
const path = require('path');
const rdkit = require('./rdkit');
let win;

function send(cmd) { if (win) win.webContents.send('menu', cmd); }

function createWindow() {
  win = new BrowserWindow({
    width: 1200, height: 780, minWidth: 860, minHeight: 540, title: 'Kekule Sketch',
    backgroundColor: '#eef2f4',
    // macOS and Windows take the icon from the built app; Linux needs it set on the window
    ...(process.platform === 'linux' ? { icon: path.join(__dirname, 'icon.png') } : {}),
    webPreferences: { preload: path.join(__dirname, 'preload.js'), contextIsolation: true, nodeIntegration: false, sandbox: true },
  });
  win.loadFile(path.join(__dirname, 'index.html'));
}

const isMac = process.platform === 'darwin';
const template = [
  ...(isMac ? [{ role: 'appMenu' }] : []),
  { label: 'File', submenu: [
    { label: 'New', accelerator: 'CmdOrCtrl+N', click: () => send('new') },
    { label: 'Open…', accelerator: 'CmdOrCtrl+O', click: () => send('open') },
    { label: 'Save as Molfile…', accelerator: 'CmdOrCtrl+S', click: () => send('save') },
    { label: 'Export / convert…', accelerator: 'CmdOrCtrl+Shift+E', click: () => send('export') },
    { label: 'Export PNG…', accelerator: 'CmdOrCtrl+E', click: () => send('png') },
    { type: 'separator' }, isMac ? { role: 'close' } : { role: 'quit' },
  ] },
  { label: 'Edit', submenu: [
    { label: 'Undo', accelerator: 'CmdOrCtrl+Z', click: () => send('undo') },
    { label: 'Redo', accelerator: 'CmdOrCtrl+Shift+Z', click: () => send('redo') },
    { type: 'separator' },
    { label: 'Add hydrogens', accelerator: 'CmdOrCtrl+H', click: () => send('addh') },
    { label: 'Generate 3D', accelerator: 'CmdOrCtrl+3', click: () => send('gen3d') },
    { label: 'Check 3D structure', accelerator: 'CmdOrCtrl+Shift+3', click: () => send('check3d') },
    { label: 'Clean up layout', accelerator: 'CmdOrCtrl+L', click: () => send('clean') },
    { label: 'Fit to window', accelerator: 'CmdOrCtrl+0', click: () => send('fit') },
    { type: 'separator' }, { role: 'cut' }, { role: 'copy' }, { role: 'paste' }, { role: 'selectAll' },
  ] },
  { label: 'View', submenu: [{ role: 'reload' }, { role: 'toggleDevTools' }, { role: 'togglefullscreen' }] },
];

ipcMain.handle('open', async () => {
  const r = await dialog.showOpenDialog(win, { properties: ['openFile'], filters: [
    { name: 'All files', extensions: ['*'] }, { name: 'Structure files', extensions: ['mol', 'sdf', 'sd', 'smi', 'smiles', 'pdb', 'ent', 'mol2', 'inchi'] }] });
  if (r.canceled || !r.filePaths[0]) return null;
  const name = path.basename(r.filePaths[0]);
  return { name, ext: path.extname(name).slice(1).toLowerCase(), text: fs.readFileSync(r.filePaths[0], 'utf8') };
});
ipcMain.handle('save', async (_e, { defaultPath, text, ext, label }) => {
  const r = await dialog.showSaveDialog(win, { defaultPath, filters: [{ name: label || 'Structure file', extensions: [ext || 'mol'] }, { name: 'All files', extensions: ['*'] }] });
  if (r.canceled || !r.filePath) return false;
  fs.writeFileSync(r.filePath, text); return true;
});
ipcMain.handle('png', async (_e, dataUrl) => {
  const r = await dialog.showSaveDialog(win, { defaultPath: 'structure.png', filters: [{ name: 'PNG image', extensions: ['png'] }] });
  if (r.canceled || !r.filePath) return false;
  fs.writeFileSync(r.filePath, Buffer.from(dataUrl.split(',')[1], 'base64')); return true;
});

// RDKit (bundled, WebAssembly): file formats, 3D generation, hydrogens in 3D, force-field energy
const safe = (f) => async (_e, ...a) => { try { return await f(...a); } catch (e) { return { ok: false, error: e.message }; } };
ipcMain.handle('rdkit:status', safe(() => rdkit.status()));
ipcMain.handle('rdkit:convert', safe((req) => rdkit.convert(req)));
ipcMain.handle('rdkit:gen3d', safe((molblock, opts) => rdkit.gen3d(molblock, opts)));
ipcMain.handle('rdkit:addhs3d', safe((molblock) => rdkit.addHs3d(molblock)));
ipcMain.handle('rdkit:energy', safe((molblock) => rdkit.energy(molblock)));

app.whenReady().then(() => {
  Menu.setApplicationMenu(Menu.buildFromTemplate(template));
  createWindow();
  app.on('activate', () => { if (!BrowserWindow.getAllWindows().length) createWindow(); });
});
app.on('window-all-closed', () => { if (!isMac) app.quit(); });
