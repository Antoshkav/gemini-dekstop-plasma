'use strict';
// Run the extracted production entry point without an account, display or network.
const assert=require('node:assert/strict'), fs=require('node:fs'), path=require('node:path');
const EventEmitter = require('node:events'), Module = require('node:module');
const root=path.resolve(process.argv[2]), profile=fs.mkdtempSync(path.join(require('node:os').tmpdir(),'gemini-profile-'));
process.once('exit',()=>fs.rmSync(profile,{force:true,recursive:true}));
globalThis.fetch=async()=>{throw new Error('Unexpected network request')};
const noop=()=>{}, yes=()=>true, no=()=>false;
const emitter=(obj)=>Object.assign(new EventEmitter(),obj);
process.on("unhandledRejection",fail);
process.on("uncaughtException",fail);
function fail(err) { console.error('TEST FAILURE:',err.stack||err); process.exit(1); }
const views=[], loads=[], tasks=[], protectedViews=[], keys=new Map(), windows=[], protocols={}, ipc=new Map();
let next=0, menu, desktop, enabled=false, finished=false;
const bounds={x:0,y:0,width:1920,height:1080},display={id:123,workArea:bounds,bounds,scaleFactor:1};
const session=emitter({setPermissionRequestHandler:noop, setPermissionCheckHandler:noop, setDisplayMediaRequestHandler:noop, fetch:async()=>new Response('',{status:503})});
class View extends EventEmitter {
  constructor() { super(); this.children=[]; this.bounds=bounds; }
  addChildView(view,i=this.children.length) {this.children.splice(i,0,view)}
  removeChildView(view) {this.children=this.children.filter(c=>c!==view)}
  setBackgroundColor(c) {}
  setVisible(v){this.visible=v}
  getVisible(){return this.visible!==false}
  setBounds(b){this.bounds=b}
  getBounds(){return this.bounds}
}
class BaseWindow extends EventEmitter {
  constructor(opts){super();this.opts=opts;this.contentView=new View;this.bounds=opts;this.visible=opts.show;windows.push(this)}
  static getAllWindows(){return windows}
  getBounds(){return this.bounds}
  getContentBounds(){return this.bounds}
  setBounds(b){this.bounds=b}
  isVisible(){return this.visible}
  isMinimized(){return false}
  isMaximized(){return false}
  isFullScreen(){return false}
  isDestroyed(){return false}
  isFocused(){return true}
  setTitle(t){}
  show(){this.visible=true}
  focus(){}
  moveTop(){}
  hide(){this.visible=false}
}
class WebContentsView extends View {
  constructor(opts){
    super(); views.push(this); protectedViews.push(opts.webPreferences);
    const wc=this.webContents=emitter({
      id:++next, session, url:'', isDestroyed:no, isLoading:no, isFocused:yes, focus:noop, getOSProcessId:()=>9876,
      send:noop, mainFrame:{}, setWindowOpenHandler(handler){wc.popup=handler}, getURL:()=>wc.url, executeJavaScript:async()=>null,
      getZoomLevel:()=>0,isCurrentlyAudible:no, isAudioMuted:no, navigationHistory:{clear:noop},
      async loadURL(url){
        loads.push(url);wc.url=url;
        if(url.startsWith("app://")) {
          let p=protocols.app({url}).then(async r=>{assert.equal(r.status,200,url); assert.ok((await r.text()).length)});
          tasks.push(p);await p;
        }
      }
    });
  }
}
class Tray extends EventEmitter {
  setToolTip(t){} setContextMenu(template){menu=template}
  isDestroyed(){return false} destroy(){this.done=true}
}
const app=emitter({isPackaged:true, userAgentFallback:'Linux Electron/44.11.2',
  setDesktopName:v=>{desktop=v}, getName:()=>'Gemini Linux',setName:noop,requestSingleInstanceLock:yes,
  getVersion:()=>'1.27.4', getPath:(k)=>k==='exe'?process.execPath:profile, getLocale:()=>'ru',
  getPreferredSystemLanguages:()=>['ru'], enableSandbox:()=>{enabled=true}, getAppMetrics:()=>[],
  commandLine:{appendSwitch:noop,hasSwitch:no,getSwitchValue:()=>''}, whenReady:()=>Promise.resolve(),isAccessibilitySupportEnabled:no,
  quit:()=>{finished=true;app.emit('before-quit')},exit:c=>{throw new Error('Unexpected exit '+c)}
});
const screen=emitter({getCursorScreenPoint:()=>({x:10,y:5}),getDisplayNearestPoint:()=>display,getPrimaryDisplay:()=>display,getDisplayMatching:()=>display,getAllDisplays:()=>[display]});
const electron={app,BaseWindow,Tray,WebContentsView,screen,session:{defaultSession:session},nativeTheme:emitter({shouldUseDarkColors:true}),
  Menu:{setApplicationMenu:noop,buildFromTemplate:t=>t}, Notification:{isSupported:no},powerMonitor:emitter({}),
  ipcMain:emitter({handle:(k,fn)=>{assert(!ipc.has(k),k);ipc.set(k,fn)},removeHandler:(k)=>ipc.delete(k)}),
  nativeImage:{createFromPath:p=>{assert.equal(path.extname(p),'.png');assert(fs.existsSync(p));return{resize:()=>({})}}},
  protocol:{registerSchemesAsPrivileged:noop,handle:(k,fn)=>protocols[k]=fn},
  globalShortcut:{register:(k,fn)=>{keys.set(k,fn);return true},unregister:k=>keys.delete(k),unregisterAll:()=>keys.clear()},
  crashReporter:{start:noop,getUploadToServer:no,getUploadedReports:()=>[]}
};
// Replace only the interactive portal in this test. Never request a real screen.
const cp=require('node:child_process');
const originalSpawn=cp.spawn;
let pickCount=0;
cp.spawn=(cmd,args,opts)=>{
  assert.equal(cmd,'/usr/bin/python3');
  assert(args.at(-1).endsWith('/linux-portal.py'));
  pickCount++;
  const script="import sys,runpy; h=runpy.run_path(sys.argv[1]); h['serve']('videotestsrc is-live=true pattern=ball ! video/x-raw,width=640,height=360,framerate=8/1',2,type('Test',(),{'closed':False})())";
  return originalSpawn(cmd, ['-I','-u','-B','-c',script,args.at(-1)],opts);
};
const orig=Module._load;
Module._load=function (id,...args) {
  if(id==='electron') return electron;
  return orig.call(this,id,...args)
};
require(path.join(root,'src/main.js'));
setTimeout(async()=>{
  await Promise.all(tasks);
  assert.ok(enabled);
  assert.equal(desktop,'local.gemini.Linux.desktop');
  assert.ok(windows[0].visible);
  assert.ok(loads.includes('app://bundle/src/loading.html'));
  assert.ok(loads.some(url=>/^https:\/\/gemini\.google\.com\/app/.test(url)));
  assert.ok(keys.size);
  console.log('Shortcut bindings',Array.from(keys.keys()));
  windows[0].hide();Array.from(keys.values())[0]();assert(windows[0].visible);
  assert.equal(menu[1].label,'Настройки');
  menu[1].click();
  await new Promise(r=>setTimeout(r,100));
  await Promise.all(tasks);
  assert.ok(loads.includes('app://bundle/src/settings/settings.html'));
  for(const opts of protectedViews){
    assert(opts.sandbox && opts.contextIsolation && !opts.nodeIntegration);
    if (opts.preload) assert(fs.existsSync(opts.preload));
  }
  const settings=views.find(v=>v.webContents.url.endsWith('/settings.html')).webContents;
  const event={sender:settings};
  assert.equal(await ipc.get('settings:get-all')({sender:views[0].webContents}),null);
  const info=await ipc.get('settings:get-all')(event);
  assert(info.updatesDisabled && !info.openAtLogin && !info.tasksEnabled && !info.speakToWindowEnabled);
  assert.equal(info.version,'1.27.4');
  assert((await ipc.get('settings:set-shortcut')(event,'Alt+Space')).success);
  assert(keys.has('Alt+Space') && !keys.has('Alt+G'));
  assert((await ipc.get('settings:set-shortcut')(event,'Alt+Shift+G')).success);
  assert(keys.has('Alt+Shift+G') && !keys.has('Alt+G'));
  assert((await ipc.get('settings:set-shortcut')(event,'None')).success);
  assert.equal(keys.size,0);
  assert((await ipc.get('settings:set-shortcut')(event,'Alt+G')).success);
  assert(keys.has('Alt+G'));
  assert.equal((await protocols.app({url:'app://untrusted/src/loading.html'})).status,403);
  for (const file of ['assets/icon.png','assets/fonts/fonts.css','src/_locales/ru/messages.json','src/settings/settings.js']) {
    const r=await protocols.app({url:'app://bundle/'+file});
    assert.equal(r.status,200);
    assert.ok((await r.arrayBuffer()).byteLength);
  }
  console.log('Requested views:',loads);
  const top=views.find(v=>v.webContents.url.endsWith('/top_bar.html')).webContents;
  const click=async(sender,act)=>{
    electron.ipcMain.emit('linux:navigate',{sender,senderFrame:sender.mainFrame},act);
    await new Promise(resolve=>setImmediate(resolve));
  };
  const chat=views[0].webContents;
  const home='https://gemini.google.com/app';
  const account='https://accounts.google.com/AccountChooser?continue='+encodeURIComponent(home);
  const adapter=require(path.join(root,'src/linux-desktop.cjs'));
  const count=loads.length;
  await click(chat,'login');
  await click(top,'https://example.org/');
  assert.equal(loads.length,count);
  await click(top,'login');
  assert.equal(chat.url,account);
  await click(top,'chat');
  assert.equal(chat.url,home);
  assert.equal(chat.popup({url:account}).action,'deny');
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(chat.url,account);
  const link='https://www.google.com/url?q='+encodeURIComponent(home);
  assert.equal(chat.popup({url:link}).action,'deny');
  await new Promise(resolve=>setImmediate(resolve));
  assert.equal(chat.url,home);
  for(const bad of ['http://gemini.google.com/app','https://gemini.google.com.evil.example/app',
    'https://gemini.google.com@example.org/app','https://example.org/?continue='+encodeURIComponent(home),
    'https://www.google.com/url?q=https%3A%2F%2Fexample.org','https://gemini.google.com:9000/app']) {
    assert.equal(adapter.destination(bad),null);
  }
  assert.equal(adapter.destination(home),home);
  assert.equal(adapter.destination(account),account);
  assert(adapter.accountStep('https://gds.google.com/?continue='+encodeURIComponent(home)));
  console.log('PASS login and internal return, rejected non-Gemini destinations and non-toolbar senders');
  const list=ipc.get('gemini:get-window-sources'),capture=ipc.get('gemini:capture-window');
  chat.mainFrame.parent=null;chat.mainFrame.url=chat.url;
  const src={sender:chat,senderFrame:chat.mainFrame};
  const wrongOrigin={sender:chat,senderFrame:{parent:null,url:'https://example.org/'}};
  assert.deepEqual(await list(wrongOrigin),[]);
  const share=require(path.join(root,'src/linux-share.cjs'));
  assert.deepEqual(await share.list(wrongOrigin),[]);
  assert.equal(pickCount,0);
  const items=await list(src);
  assert.equal(items.length,1);
  const {id,thumbnailDataUrl}=items[0];
  const size=url=>{assert(url.startsWith('data:image/png;base64,'));
    let bytes=Buffer.from(url.split(',')[1],'base64');
    return [bytes.readUInt32BE(16),bytes.readUInt32BE(20)]};
  assert.deepEqual(size(thumbnailDataUrl),[320,180]);
  assert.equal((await list(src))[0].id,id);
  await assert.rejects(capture(wrongOrigin,id));
  await assert.rejects(capture(src,'window:999:0'));
  const a=await capture(src,id);
  assert.deepEqual(size(a),[640,360]);
  await new Promise(resolve=>setTimeout(resolve,300));
  const b=await capture(src,id);
  assert.notEqual(a,b);assert.equal(pickCount,1);
  await click(top,'stop');
  await assert.rejects(capture(src,id));
  const second=await list(src);
  assert.notEqual(second[0].id,id);
  chat.emit('did-start-navigation',{},'https://accounts.google.com/',false,true);
  await assert.rejects(capture(src,second[0].id));
  const last=await list(src);
  menu.find(item=>item.label==='Свернуть в трей').click();
  assert.equal(windows[0].visible,false);
  await assert.rejects(capture(src,last[0].id));
  menu[0].click();
  assert.ok(windows[0].visible);
  console.log('PASS tray hide, capture revoked, restore and hotkey selection');
  console.log('PASS preview + two distinct frames from one source, denied stale or untrusted reads, stop + navigation');
  menu.at(-1).click();assert(finished);assert.equal(keys.size,0);
  console.log('PASS',protectedViews.length,'views,',ipc.size,'IPC handlers. No live network or display.');
  process.exit(0)
},600)
