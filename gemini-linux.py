#!/usr/bin/env python3
"""Сборка неофициальной версии Gemini Desktop для CachyOS / Arch x86_64.

Работает без root, Wine, npm и API-ключа. Использует ресурсы оригинала из
GeminiSetup 1.27.4 и пакет Electron 44 из Arch Linux Archive. Оригинальные
файлы не изменяются. Для чатов требуется подключение к сервису Google.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import struct
import subprocess
import sys
import tempfile
from urllib.request import urlopen

VERSION = "1.27.4"
ELECTRON = "44.11.2"
APP_ID = "local.gemini.Linux"
HERE = Path(__file__).resolve().parent
# Контрольные суммы полного установщика и пакета из базы Arch extra.
WIN = (f"GeminiSetup-{VERSION}_uncompressed.exe",
       "https://dl.google.com/release2/Google%20DeepMind/i33wzgastro4fkxl34gfxj4rc4_1.27.4/",
       "45ab8e3efe46777b41c5e97f817599669fa4a7a9dbf98ffe46c37c906023c77f")
LIN = (f"electron44-{ELECTRON}-1-x86_64.pkg.tar.zst",
       "https://archive.archlinux.org/packages/e/electron44/",
       "7bab2a6f2d7c7415814b228cc1971c49cf7a595ed6c5c35a785f23e1ce187b6a")

LINUX = HERE / "linux"
MANIFEST_SHA256 = "eeb79e75a103915be6ecb815aba5b7d697c5099ff626957b447634ece6ab6a63"


def change(source, before, after):
    if source.count(before) != 1:
        raise ValueError(f"Неожиданная структура Gemini в месте {before[:45]!r}")
    return source.replace(before, after, 1)


def adapt(app):
    meta_file = app / "package.json"
    meta = json.loads(meta_file.read_text())
    meta.update(version=VERSION, desktopName=APP_ID+".desktop",
                productName="Gemini Linux", description="Gemini Desktop • Linux (unofficial)")
    meta_file.write_text(json.dumps(meta, ensure_ascii=False, indent=2)+"\n")
    src = app / "src"
    main = src / "main.js"
    js = main.read_text()
    if hashlib.sha256(main.read_bytes()).hexdigest() != 'e6a5720cd07e800e76e217f7a28990f0f79fb2a53042730d7b48caf5c6a191a7':
        raise ValueError("Версия main.js не совпадает с ожидаемой")
    # In this build, oS is the existing handler for messages from GeminiAppLauncher.
    # Retain the application's own menus, permission prompts, auth and preload code.
    edits = [
        ('async t=>$e(t)?V7():[]','async t=>$e(t)?linuxShare.list(t):[]'),
        ('return j7(e)}))','return linuxShare.capture(t,e)}))'),
        ('ap.trackView(r),r.setBackgroundColor','ap.trackView(r),linuxShare.toolbar(r.webContents),r.setBackgroundColor'),

        # Chrome's fallback must not hand a Gemini sign-in link to Firefox.
        ('let n=X2(e.href);if(h.info("security"', 'if(linuxNavigate(e.href))return;let n=X2(e.href);if(h.info("security"'),
        ('let W=hc(y);if(ps(y)', 'if(linuxDesktop.destination(y)&&linuxNavigate(y))return{action:"deny"};let W=hc(y);if(ps(y)'),
        ('if(!p.shouldAllowNavigation(y)&&!ye){','if(!p.shouldAllowNavigation(y)&&!ye&&!linuxDesktop.accountStep(y)){'),
        ('!p.shouldAllowNavigation(y)&&!L&&(', '!p.shouldAllowNavigation(y)&&!L&&!linuxDesktop.accountStep(y)&&('),
        ('ap.onIpc(jY,a),ap.bindWindow(t)', '''ap.onIpc(jY,a),ap.onIpc("linux:navigate",(evt,action)=>{
          if(B(evt,r)&&evt.senderFrame===r.webContents.mainFrame&&r.webContents.getURL()===Ie("top_bar","top_bar.html")&&
             (action==="login"||action==="chat"||action==="stop")){if(action==="stop")linuxShare.stop();else linuxNavigate(action)}
        }),ap.bindWindow(t)'''),
        ('return[{label:g("menu_file"),submenu:[{label:g("menu_settings")',
         'return[{label:g("menu_file"),submenu:[{label:"К чату Gemini",click:()=>linuxNavigate("chat")},{label:"Войти в Google",click:()=>linuxNavigate("login")},{label:"Свернуть в трей",enabled:linuxDesktop.canHide(),click:linuxHide},{type:"separator"},{label:g("menu_settings")'),
        ('t.includes("--switch-account")?rS():', 't.includes("--login")?linuxNavigate("login"):t.includes("--chat")?linuxNavigate("chat"):t.includes("--switch-account")?rS():'),
        ('ha()?void 0:t.loadURL(i)', 'ha()||process.argv.includes("--login")&&!linuxLoginStarted?(linuxLoginStarted=true,void 0):t.loadURL(i)'),
        ('F.app.setAppUserModelId(Wd)', 'F.app.setDesktopName("'+APP_ID+'.desktop")'),
        ('r=cO();F.app.setPath("crashDumps",r),', 'r=F.app.getPath("crashDumps");'),
        ('uf(),yO(oS)', 'linuxDesktop.start(oS,mH(),g,linuxHide)'),
        ('i.on("hide",o),i.on("show",s)', 'i.on("hide",linuxShare.stop),i.on("hide",o),i.on("show",s)'),
        ('IB(Cb(WP()),()=>{an()})','IB(Cb(WP()),()=>{an()}),linuxRefresh()'),
        ('return i.success&&void 0,i}', 'return i.success&&linuxRefresh(),i}'),
        ('return n.success&&void 0,n}', 'return n.success&&linuxRefresh(),n}'),
        ('function L0(){return pn()||Sr()}', 'function L0(){return false}'),
        (',e||t.setVisibleOnAllWorkspaces(!0,{visibleOnFullScreen:!0})', ''),
        ('(x!=="dev"||Yd())&&uk($H)', 'void 0'),
        ('(x!=="dev"||Yd())&&Xw(),a0();return', 'return'),
        ('let d=x==="dev"&&!Yd(),p=C1()', 'let d=true,p=C1()'),
        ('Promise.allSettled([Mg(),nx()])', 'Promise.allSettled([false,false])'),
        ('let w=await Mg();if(Ts()', 'let w=false;if(Ts()'),
        ('openAtLogin:!0,disableShortcutInFullScreen', 'openAtLogin:!1,disableShortcutInFullScreen'),
        ('function Kp(){if(Ud!==void 0)', 'function Kp(){if(process.platform==="linux")return null;if(Ud!==void 0)'),
    ]
    for old, new in edits:
        js = change(js, old, new)
    main.write_text("""const linuxDesktop = require('./linux-desktop.cjs');
const linuxShare = require('./linux-share.cjs');
let linuxLoginStarted=false;
function linuxNavigate(action) { return linuxDesktop.open(Qn(), yi(), action); }
function linuxHide() { if (linuxDesktop.canHide()) { linuxShare.stop(); Na(); } }
function linuxRefresh() { linuxDesktop.refresh(Mo(), pn() ? gl() : "None", YV); }
""" + js)
    shutil.copyfile(LINUX / "desktop.cjs", src / "linux-desktop.cjs")
    shutil.copyfile(LINUX / "screen-share.cjs", src / "linux-share.cjs")
    shutil.copyfile(LINUX / "portal.py", src / "linux-portal.py")
    bar = src/"top_bar"/"top_bar.html"
    html = change(bar.read_text(), '</style>', """
    .linux-link{font:500 12px var(--font-family);border:0;border-radius:20px;cursor:pointer;
      padding:5px 11px;line-height:16px;white-space:nowrap;margin-inline-end:4px;
      color:var(--text-secondary);background:transparent;-webkit-app-region:no-drag}
    .linux-link:hover,.linux-link:focus-visible{background:var(--hover-bg);color:var(--text-primary)}
    .linux-link:focus-visible{outline:2px solid var(--focus-ring)}
    #linux-stop{color:white;background:#ad2338;display:block}
    #linux-stop[hidden]{display:none}
    #linux-stop:hover{background:#90162b}
    @media(max-width:620px){.actions-area:has(#linux-stop:not([hidden])) #linux-login{display:none}}
    @media(max-width:480px){.actions-area:has(#linux-stop:not([hidden])) #linux-chat{display:none}}
    @media(max-width:480px){.app-title-area{display:none}}
    @media(max-width:370px){.linux-link{padding-inline:6px}#linux-login{display:none}}
    </style>""")
    bar.write_text(change(html, '<div class="actions-area">', '''<div class="actions-area">
      <button class="linux-link" type="button" id="linux-stop" hidden title="Отключить выбранное окно от Gemini">Остановить показ</button>
      <button class="linux-link" type="button" id="linux-chat" title="Открыть Gemini в этом окне">К чату</button>
      <button class="linux-link" type="button" id="linux-login" title="Войти или сменить аккаунт Google">Аккаунт</button>'''))
    preload = src/"top_bar"/"top_bar_preload.js"
    with preload.open("a") as f:
        f.write("""
window.addEventListener('DOMContentLoaded', () => {
  const stop=document.getElementById('linux-stop');
  require('electron').ipcRenderer.on('linux:cast-status',(_,state)=>{
    stop.hidden = state==='off';
    stop.textContent = state==='selecting' ? 'Отменить выбор' : 'Остановить показ';
  });
  for (const action of ['chat','login','stop']) {
    document.getElementById('linux-'+action)?.addEventListener('click', () =>
      require('electron').ipcRenderer.send('linux:navigate', action));
  }
});
""")
    settings = src / "settings" / "settings.html"
    css = """
    .setting-item:has(#toggle-open-at-login),
    .setting-item:has(#toggle-disable-shortcut-in-fullscreen),
    #check-for-updates-btn, #modal-top-update-banner { display:none!important }
    """
    settings.write_text(change(settings.read_text(), '</style>', css+'</style>'))
    for lang, note in [('ru', 'Неофициальная сборка для Linux · обновление вручную'),
                       ('en', 'Unofficial Linux build · manual updates')]:
        loc = src / "_locales" / lang / "messages.json"
        data = json.loads(loc.read_bytes())
        data["settings_about_desc"]["message"] = note
        loc.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n")


def unpack_asar(path, dest):
    """Read regular files, including unpacked assets, with size + integrity checks."""
    data = path.read_bytes()
    a, b, c, size = struct.unpack_from("<4I", data)
    if a != 4 or b != c+4 or size > b-8 or 8+b > len(data):
        raise ValueError("Повреждён заголовок ASAR")
    tree = json.loads(data[16:16+size])
    external = path.with_name(path.name+".unpacked")

    def walk(node, rel):
        for name, entry in node["files"].items():
            if not name or name in (".", "..") or "/" in name or "\\" in name or "\0" in name or "link" in entry:
                raise ValueError("Неожиданный путь в ASAR")
            target = rel / name
            if "files" in entry:
                walk(entry, target)
                continue
            if target.suffix.lower() in (".node", ".ico", ".dll", ".exe"):
                continue
            if entry.get("unpacked"):
                body = (external / target).read_bytes()
            else:
                offset, length = int(entry["offset"]), entry["size"]
                if offset < 0 or length < 0 or offset + length > len(data) - 8 - b:
                    raise ValueError(f"Недопустимый диапазон ASAR для {target}")
                start = 8 + b + offset
                body = data[start:start+length]
            digest = entry["integrity"]
            if (len(body) != entry["size"] or digest["algorithm"] != "SHA256"
                    or hashlib.sha256(body).hexdigest() != digest["hash"]):
                raise ValueError(f"Не прошла проверка {target}")
            (dest/target).parent.mkdir(parents=True, exist_ok=True)
            (dest/target).write_bytes(body)
    walk(tree, Path())


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def obtain(info, source, work, offline):
    name, url, wanted = info
    home = Path.home()
    dirs = [source, HERE, home/"Загрузки", home/"Downloads"]
    if shutil.which("xdg-user-dir"):
        val = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True)
        if not val.returncode and val.stdout.strip():
            dirs.append(Path(val.stdout.strip()))
    path = next((d/name for d in dirs if d and (d/name).is_file()), None)
    if not path:
        if offline:
            raise FileNotFoundError(f"Нужен {name}. Скачай его в папку скрипта с {url+name}")
        path = work / name
        print(f"Загружаю {name}…", flush=True)
        with urlopen(url+name, timeout=90) as response, path.open("xb") as out:
            if not response.url.startswith("https://"):
                raise ValueError("Скачивание прервано из-за перехода с HTTPS")
            shutil.copyfileobj(response, out, 1024*1024)
    if sha(path) != wanted:
        raise ValueError(f"Не совпадает SHA-256 у {path}. Сборка остановлена.")
    print(f"SHA-256 совпадает · {name}", flush=True)
    return path


def verify(root):
    meta = root / "checksums.json"
    if meta.is_symlink() or sha(meta) != MANIFEST_SHA256:
        raise ValueError("Неизвестная сборка или испорченный список контрольных сумм")
    manifest = json.loads(meta.read_bytes())
    entries = list(root.rglob("*"))
    files = {str(p.relative_to(root)) for p in entries if p.is_file()}
    if files != (set(manifest) | {"checksums.json"}) or any(p.is_symlink() for p in entries):
        raise ValueError("Состав файлов приложения отличается от исходной сборки")
    for file, expected in manifest.items():
        if sha(root/file) != expected:
            raise ValueError("Изменён или повреждён файл "+file)
    app = root / "lib/resources/app"
    for required in ("src/preload.js", "src/linux-desktop.cjs", "src/_locales/ru/messages.json",
                     "src/loading.html", "src/top_bar/top_bar.html", "assets/icon.png"):
        if not (app/required).is_file():
            raise ValueError(f"Нет {required}")
    env = {k:v for k,v in os.environ.items() if k not in {"NODE_OPTIONS", "NODE_PATH"}}
    subprocess.run([root/"lib/gemini-linux", "-e", (LINUX / "verify.cjs").read_text(encoding="utf-8")], cwd=root, check=True,
                   env=dict(env, ELECTRON_RUN_AS_NODE="1"), timeout=25)


def build(root, args):
    seven = shutil.which("7z") or shutil.which("7zz")
    if not seven or not shutil.which("bsdtar"):
        raise RuntimeError("Требуются 7zip и libarchive (bsdtar).")
    root.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=root.parent, prefix=".gemini-build-") as tmp:
        work = Path(tmp)
        win = obtain(WIN, args.source, work, args.offline)
        lin = obtain(LIN, args.source, work, args.offline)
        dist = work / "dist"
        dist.mkdir()
        print("Извлекаю ресурсы Gemini и Linux-версию Electron…", flush=True)
        subprocess.run([seven, "x", "-y", "-o"+str(work/"win"), str(win.resolve()),
                        f"app-{VERSION}/resources/*", "-xr!*.node", "-xr!*.ico"],
                       stdout=subprocess.DEVNULL, check=True)
        subprocess.run(["bsdtar", "--no-same-owner", "-xf", str(lin.resolve()),
                        "-C", str(work), "usr/lib/electron44"], check=True)
        lib = dist/"lib"
        (work/"usr/lib/electron44").rename(lib)
        (lib/"electron").rename(lib/"gemini-linux")
        (lib/"resources/default_app.asar").unlink(missing_ok=True)
        app = lib/"resources/app"
        unpack_asar(work/f"win/app-{VERSION}/resources/app.asar", app)
        adapt(app)
        shutil.copyfile(HERE / "LICENSE", dist / "LICENSE.linux")
        shutil.copyfile(HERE / "NOTICE.md", dist / "NOTICE.md")
        shutil.copyfile(LINUX / "launcher.sh", dist / "gemini")
        (dist/"gemini").chmod(0o755)
        hashes = {str(p.relative_to(dist)):sha(p) for p in sorted(dist.rglob("*")) if p.is_file()}
        (dist/"checksums.json").write_text(json.dumps(hashes, indent=2)+"\n")
        verify(dist)
        dist.rename(root)
        print(f"Сборка готова · {root/'gemini'}", flush=True)


def desktop_entry(root):
    """Render the package's launcher for an arbitrary portable directory."""
    if any(c in str(root) for c in '\r\n\t'):
        raise ValueError("Неподдерживаемые символы в пути")
    command = str(root/"gemini").replace('%','%%')
    command = ''.join(('\\'+c if c in ('"', '\\', '$', chr(96)) else c) for c in command)
    command = '"'+command.replace('\\','\\\\')+'"'
    icon = str(root/"lib/resources/app/assets/icon.png").replace('\\','\\\\')
    contents = (LINUX / (APP_ID + ".desktop")).read_text(encoding="utf-8")
    return "".join(
        line.replace("Exec=gemini-linux", "Exec=" + command, 1) if line.startswith("Exec=")
        else "Icon=" + icon + "\nX-GeminiLinux-Managed=true\n" if line.startswith("Icon=")
        else line for line in contents.splitlines(keepends=True)
    )


def shortcut(root, remove=False):
    """Only manage the exact launcher generated for this directory."""
    menu = Path(os.environ.get("XDG_DATA_HOME") or (Path.home()/".local/share")) / "applications"
    path = menu / (APP_ID+".desktop")
    contents = desktop_entry(root)
    if path.is_symlink() or (path.exists() and (not path.is_file() or path.read_text() != contents)):
        raise FileExistsError(f"Сохранил существующий ярлык без изменений. Проверь файл {path}")
    if remove:
        path.unlink(missing_ok=True)
        print(f"Ярлык удалён · {path}")
        return
    menu.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=menu, delete=False, encoding="utf-8") as f:
        f.write(contents)
    try:
        os.chmod(f.name, 0o644)
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)
    print(f"В меню добавлен Gemini Linux · {path}", flush=True)


def smoke_test(root):
    """Run the patched entry point in a disposable profile with simulated windows."""
    with tempfile.TemporaryDirectory(prefix="gemini-test-") as tmp:
        env = {k: v for k, v in os.environ.items()
               if k not in {"NODE_OPTIONS", "NODE_PATH", "DISPLAY", "WAYLAND_DISPLAY",
                            "DBUS_SESSION_BUS_ADDRESS", "XDG_RUNTIME_DIR"}}
        env.update(HOME=tmp, XDG_CONFIG_HOME=tmp + "/config", XDG_CACHE_HOME=tmp + "/cache",
                   XDG_DATA_HOME=tmp + "/data", ELECTRON_RUN_AS_NODE="1",
                   GEMINI_ENABLE_LOCAL_FILE_SYSTEM="false", GEMINI_ENABLE_SPEAK_TO_WINDOW="false")
        subprocess.run([root / "lib/gemini-linux", HERE / "tests/smoke.cjs",
                        root / "lib/resources/app"], cwd=tmp, env=env, check=True, timeout=45)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="папка с исходными файлами EXE и pkg.tar.zst")
    parser.add_argument("--output", type=Path, help="папка для собранной программы")
    parser.add_argument("--install", action="store_true", help="добавить в меню приложений")
    parser.add_argument("--offline", action="store_true", help="не загружать исходные файлы из сети")
    parser.add_argument("--x11", action="store_true", help="использовать X11 или XWayland")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--build-only", action="store_true", help="собрать без запуска")
    group.add_argument("--check", action="store_true", help="проверить существующую сборку без запуска")
    group.add_argument("--test", action="store_true", help="проверить готовую сборку и запустить автономные тесты")
    group.add_argument("--remove-shortcut", action="store_true", help="убрать только ярлык этой сборки")
    args = parser.parse_args()
    if sys.platform != 'linux' or platform.machine() != "x86_64":
        parser.error("Сборка предназначена для 64-битной CachyOS / Arch Linux x86_64.")
    if os.geteuid() == 0:
        parser.error("Запускай от обычного пользователя без sudo.")
    root = (args.output or HERE/"Gemini-Linux").expanduser().resolve()
    if args.remove_shortcut:
        if args.install:
            parser.error("--install и --remove-shortcut несовместимы")
        shortcut(root, remove=True)
        return
    if root.exists() or args.check or args.test:
        if not (root/"checksums.json").is_file():
            raise ValueError(f"Нет сборки в {root}. Для новой сборки укажи новую папку через --output.")
        verify(root)
    else:
        build(root, args)
    if args.test:
        smoke_test(root)
    if args.install:
        shortcut(root)
    if not (args.build_only or args.check or args.test):
        exe = root/"gemini"
        os.execv(exe, [str(exe)]+(["--x11"] if args.x11 else []))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, KeyError, struct.error) as exc:
        sys.exit(f"Ошибка Gemini Linux · {exc}")
