'use strict';
// Only accept the existing authenticated IPC route. The portal gives this
// helper one explicitly selected video node, never an ambient desktop feed.
const {app, dialog} = require('electron');
const {randomInt} = require('node:crypto');
const {spawn} = require('node:child_process');
const path = require('node:path');
let active=null, toolbar=null;
function status() {
  if (toolbar && !toolbar.isDestroyed())
    toolbar.send('linux:cast-status', active ? (active.preview ? 'sharing':'selecting') : 'off');
}
exports.toolbar = wc => {
  toolbar=wc;
  wc.on('dom-ready',status);
};
function finish(s, error) {
  if (!s || active!==s) return;
  active=null;
  clearTimeout(s.timer);
  s.owner.removeListener('destroyed',s.end);
  s.owner.removeListener('render-process-gone',s.end);
  s.owner.removeListener('did-start-navigation',s.nav);
  s.owner.removeListener('did-navigate-in-page',s.inPage);
  if (!s.child.stdin.destroyed) s.child.stdin.end('stop\n');
  if (s.child.exitCode===null && !s.child.signalCode) {
    const t=setTimeout(()=>{if(s.child.exitCode===null&&!s.child.signalCode)s.child.kill()},350);
    t.unref();
  }
  s.preview=null;
  if (s.reply) s.reply(null);
  status();
  if (error && !s.owner.isDestroyed()) {
    console.warn('[Gemini Linux] ScreenCast failed:',error);
    dialog.showMessageBox({type:'warning',title:'Gemini Linux',
      message:'Не удалось получить изображение из KDE',
      detail:'Закрой окно выбора, запусти показ ещё раз и выбери открытое окно или монитор. Если ошибка повторится, проверь PipeWire и GStreamer.\n'+error,
      buttons:['Закрыть']}).catch(()=>{});
  }
}
exports.stop=()=>finish(active);
app.on('before-quit',exports.stop);
function arm(s,ms) {
  clearTimeout(s.timer);
  s.timer=setTimeout(s.end,ms);
  s.timer.unref();
}
function request(s,first) {
  return new Promise(resolve=>{
    s.reply=answer=>{s.reply=null;resolve(answer)};
    arm(s,first ? 120000 : 10000);
    if (!first) s.child.stdin.write('frame\n');
  });
}
function launch(owner, frame) {
  const child=spawn('/usr/bin/python3',['-I','-B','-u',path.join(__dirname,'linux-portal.py')],
    {stdio:['pipe','pipe','pipe']});
  const s={owner,frame,child,id:'window:'+randomInt(1,2**46)+':0',preview:null};
  active=s;
  s.end=()=>finish(s);
  s.nav=(_,url,sameDoc,main)=>{if(main && !sameDoc)s.end()};
  s.inPage=(_,url,main)=>{if (main && !url.startsWith('https://gemini.google.com/'))s.end()};
  owner.once('destroyed',s.end);
  owner.once('render-process-gone',s.end);
  owner.on('did-start-navigation',s.nav);
  owner.on('did-navigate-in-page',s.inPage);
  child.on('error',()=>finish(s,'Не запустился Python'));
  child.stdin.on('error',s.end);
  let line='',reason='';
  child.stderr.setEncoding('utf8');
  child.stderr.on('data',data=>{
    const m=/ScreenCast: ([A-Za-z0-9_]+)/.exec(data);
    if(m)reason=m[1];
  });
  child.on('close',code=>finish(s, code && !s.preview ? (reason || 'PipeWire '+code):null));
  child.stdout.setEncoding('utf8');
  child.stdout.on('data',chunk=>{
    if(active!==s) return;
    line+=chunk;
    if(line.length>24000000) return finish(s,'Слишком большой кадр');
    if(!line.endsWith('\n')) return;
    let msg;
    try{msg=JSON.parse(line)}catch{return finish(s,'Формат кадра')}
    line='';
    if(!s.reply || !msg.image?.startsWith('data:image/png;base64,iVBOR')) return finish(s,'Данные кадра');
    s.reply(msg);
  });
  status();
  return s;
}
function trusted(evt) {
  const contents=evt.sender;
  return !!contents && !contents.isDestroyed() && !!evt.senderFrame &&
    evt.senderFrame===contents.mainFrame &&
    contents.getURL().startsWith('https://gemini.google.com/');
}
function owns(s,evt) {
  return !!s && s===active && s.owner===evt.sender && s.frame===evt.senderFrame && trusted(evt);
}
exports.list=async evt=>{
  if (!trusted(evt) || (active && !owns(active,evt))) return [];
  const s=active || launch(evt.sender,evt.senderFrame);
  if(!s.ready) s.ready=request(s,true).then(data=>{
    if(!data || !owns(s,evt)) {finish(s);return false}
    s.preview={id:s.id, name:data.kind===1?'Экран KDE':'Окно KDE', thumbnailDataUrl:data.image};
    arm(s,60000);
    status();
    return true;
  });
  return (await s.ready) && owns(s,evt) ? [s.preview] : [];
};
exports.capture=async(evt,id)=>{
  const s=active;
  if(!owns(s,evt)||!s.preview||s.id!==id) throw Error('Выбери окно в KDE ещё раз.');
  if(!s.next) s.next=request(s,false).finally(()=>{s.next=null});
  const data=await s.next;
  if(!data || !owns(s,evt))throw Error('Показ остановлен');
  arm(s,90000);
  return data.image;
};
