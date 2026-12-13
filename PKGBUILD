# Build locally from a complete checkout. Only the two upstream inputs are fetched.
pkgname=gemini-desktop-linux
pkgver=1.27.4
pkgrel=2
pkgdesc='Unofficial Gemini Desktop port with a KDE and PipeWire screen picker'
arch=('x86_64')
url='https://gemini.google.com/'
license=('MIT' 'LicenseRef-Gemini-Desktop')
depends=(
  'bash' 'coreutils' 'c-ares' 'libgcc' 'glibc' 'gtk3' 'libevent' 'libffi'
  'libpulse' 'nss' 'zlib' 'fontconfig' 'brotli' 'libjpeg-turbo' 'flac' 'libdrm'
  'libxml2' 'minizip' 'opus' 'libxslt' 'harfbuzz' 'freetype2'
  'python' 'python-gobject' 'gdk-pixbuf2' 'gst-plugins-base-libs'
  'gst-plugin-pipewire' 'pipewire' 'xdg-desktop-portal'
)
optdepends=('xdg-desktop-portal-kde: window and display selection on Plasma')
makedepends=('7zip' 'libarchive')
options=('!strip' '!debug')
_win="GeminiSetup-${pkgver}_uncompressed.exe"
_linux='electron44-44.11.2-1-x86_64.pkg.tar.zst'
source=(
  "https://dl.google.com/release2/Google%20DeepMind/i33wzgastro4fkxl34gfxj4rc4_${pkgver}/${_win}"
  "https://archive.archlinux.org/packages/e/electron44/${_linux}"
)
noextract=("$_win" "$_linux")
sha256sums=(
  '45ab8e3efe46777b41c5e97f817599669fa4a7a9dbf98ffe46c37c906023c77f'
  '7bab2a6f2d7c7415814b228cc1971c49cf7a595ed6c5c35a785f23e1ce187b6a'
)

build() {
  python3 "$startdir/gemini-linux.py" --build-only --offline --source "$srcdir" --output "$srcdir/app"
}

check() {
  python3 "$startdir/gemini-linux.py" --output "$srcdir/app" --test
}

package() {
  local id='local.gemini.Linux'
  install -dm755 "$pkgdir/opt" "$pkgdir/usr/bin"
  cp -R --preserve=mode,timestamps "$srcdir/app" "$pkgdir/opt/$pkgname"
  ln -s "/opt/$pkgname/gemini" "$pkgdir/usr/bin/gemini-linux"
  install -Dm644 "$startdir/linux/$id.desktop" "$pkgdir/usr/share/applications/$id.desktop"
  install -Dm644 "$srcdir/app/lib/resources/app/assets/icon.png" \
    "$pkgdir/usr/share/icons/hicolor/256x256/apps/$id.png"
  install -Dm644 "$startdir/LICENSE" "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
  install -Dm644 "$startdir/NOTICE.md" "$pkgdir/usr/share/licenses/$pkgname/NOTICE.md"
  ln -s "/opt/$pkgname/lib/LICENSE" "$pkgdir/usr/share/licenses/$pkgname/Electron.txt"
  ln -s "/opt/$pkgname/lib/LICENSES.chromium.html" "$pkgdir/usr/share/licenses/$pkgname/Chromium.html"
}
