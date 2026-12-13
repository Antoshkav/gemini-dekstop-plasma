'use strict';
// Called only by the local main process. Google handles account access.
const {app, Tray, Menu, globalShortcut} = require('electron');
const HOME = 'https://gemini.google.com/app';
const chooser = 'https://accounts.google.com/AccountChooser?continue=' + encodeURIComponent(HOME);
const parseHttps = raw => {
  try {
    const u = new URL(raw);
    if(u.protocol === 'https:' && !u.username && !u.password && !u.port) return u;
  } catch {}
  return null;
};
function chat(u) {
  return u && u.hostname === 'gemini.google.com' &&
    /^\/(?:u\/\d+\/)?(?:app(?:\/.*)?)?$/.test(u.pathname);
}
// Keep only the Gemini return trip in the client. Never import browser cookies
// or forward arbitrary return URLs, OAuth codes or tokens between applications.
function destination(raw) {
  const u = parseHttps(raw);
  if (!u) return null;
  if (chat(u)) return u.href;
  if (['www.google.com','google.com'].includes(u.hostname) && u.pathname === '/url') {
    const dest = parseHttps(u.searchParams.get('url') || u.searchParams.get('q'));
    return chat(dest) ? dest.href : null;
  }
  if (['accounts.google.com','gds.google.com','myaccount.google.com'].includes(u.hostname)
      && chat(parseHttps(u.searchParams.get('continue')))) return u.href;
  return null;
}
exports.destination = destination;
exports.accountStep = raw => {
  const u = parseHttps(raw);
  return !!u && u.hostname === 'gds.google.com' && !!destination(raw);
};
exports.open = function (contents, win, action) {
  const target = action === 'login' ? chooser : action === 'chat' ? HOME : destination(action);
  if (!target || !contents || contents.isDestroyed() || !win || win.isDestroyed()) return false;
  if (win.isMinimized()) win.restore();
  win.show();
  win.focus();
  // Defer until Electron has finished cancelling a possible popup.
  setImmediate(() => {
    if (contents.isDestroyed()) return;
    contents.loadURL(target).catch(err => {
      if (err.code !== 'ERR_ABORTED') console.warn('Gemini navigation:',err.code || 'failed');
    });
  });
  return true;
};
let tray;
const active = new Map();
let send;
function updateKey(slot, shortcut, accelerator, command) {
  const old = active.get(slot);
  if (old && old === accelerator) return;
  if (old) {
    try { globalShortcut.unregister(old); } catch (err) { console.warn(err.message); }
    active.delete(slot);
  }
  let registered = !accelerator;
  try {
    if (accelerator) {
      registered = globalShortcut.register(accelerator, () => send({cmd: command}));
      if (registered) active.set(slot, accelerator);
    }
  } catch (err) { console.warn('Gemini shortcut:', err.message); registered = false; }
  send({cmd:'HOTKEY_STATUS', slot, shortcut, registered});
}
exports.canHide = () => !!tray && !tray.isDestroyed();
exports.start = function (dispatch, icon, label, hide) {
  send = dispatch;
  try {
    tray = new Tray(icon.resize({width:32,height:32}));
    tray.setToolTip('Gemini');
    tray.on('click', () => send({cmd:'SHOW'}));
    const item = (text, action) => ({label:text, click:() => send({cmd:action})});
    tray.setContextMenu(Menu.buildFromTemplate([
      item('Gemini', 'SHOW'),
      item(label('menu_settings'), 'OPEN_SETTINGS'),
      {label:'Свернуть в трей', click:hide},
      item(label('menu_reload'), 'RELOAD'),
      {type:'separator'},
      item(label('menu_exit'), 'QUIT')
    ]));
  } catch (err) {
    if (exports.canHide()) tray.destroy();
    tray = null;
    console.warn('Gemini tray:', err.message);
  }
  app.once('before-quit', () => {
    globalShortcut.unregisterAll();
    active.clear();
    if (tray && !tray.isDestroyed()) tray.destroy();
  });
};
exports.refresh = function (full, mini, convert) {
  if (!send) return;
  updateKey('main', full, convert(full), 'SHOW');
  updateKey('minichat', mini, convert(mini), 'MINICHAT_TRIGGER');
};
