const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('api', {
  open: () => ipcRenderer.invoke('open'),
  save: (defaultPath, text, ext, label) => ipcRenderer.invoke('save', { defaultPath, text, ext, label }),
  rdkitStatus: () => ipcRenderer.invoke('rdkit:status'),
  rdkitConvert: (req) => ipcRenderer.invoke('rdkit:convert', req),
  rdkitGen3d: (molblock, opts) => ipcRenderer.invoke('rdkit:gen3d', molblock, opts),
  rdkitAddHs3d: (molblock) => ipcRenderer.invoke('rdkit:addhs3d', molblock),
  rdkitEnergy: (molblock) => ipcRenderer.invoke('rdkit:energy', molblock),
  png: (dataUrl) => ipcRenderer.invoke('png', dataUrl),
  onMenu: (cb) => ipcRenderer.on('menu', (_e, cmd) => cb(cmd)),
});
