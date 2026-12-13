# Gemini Desktop for Linux

[Русский](README.md) · [Development and testing](CONTRIBUTING.md) · [MIT license](LICENSE) · [Third-party components](NOTICE.md)

An independent project for adapting desktop applications to Linux. It currently supports **Gemini Desktop 1.27.4** on **CachyOS and Arch Linux x86_64**.

> This project is not affiliated with Google. Google does not develop, endorse or support this port.

The builder extracts the application resources from the Windows installer and runs them on Electron **44.11.2** for Linux. It requires no Wine, npm or Gemini API key. The launcher and Linux controls currently use Russian.

The client supports Google sign-in, chat, microphone input, a tray menu, configurable shortcuts and single-window or monitor sharing on KDE Plasma. Chat requires internet access. Account and feature availability depend on Google.

## Install

Open a terminal in the complete source directory. Use one of the methods below. The two upstream inputs total about 491 MiB. Both SHA-256 digests are checked before extraction.

### Arch package

With `base-devel` installed, run the following command as a regular user.

```sh
makepkg -si
```

This installs missing dependencies through pacman, builds the application, runs the smoke test and prompts for package installation. Use `makepkg -s` to build the package only. The PKGBUILD reads local files from the checkout. Install `xdg-desktop-portal-kde` for the Plasma screen picker.

Launch **Gemini Linux** from the desktop menu or run `gemini-linux`. To uninstall, close the app and run `sudo pacman -R gemini-desktop-linux`. This leaves the user profile in place.

### Portable build

This method needs Python 3, 7zip, libarchive and the runtime dependencies listed in [PKGBUILD](PKGBUILD). Use it without sudo.

```sh
python3 gemini-linux.py --install
```

The command creates a `Gemini-Linux` directory, adds a personal desktop entry and starts the app. Keep the directory in place. Run `./Gemini-Linux/gemini` to launch it directly. Before deleting the directory, run `python3 gemini-linux.py --remove-shortcut` to remove its desktop entry. The builder leaves other installations' shortcuts alone.

For a build without network downloads, place the [Google installer](https://dl.google.com/release2/Google%20DeepMind/i33wzgastro4fkxl34gfxj4rc4_1.27.4/GeminiSetup-1.27.4_uncompressed.exe) and [Arch Electron package](https://archive.archlinux.org/packages/e/electron44/electron44-44.11.2-1-x86_64.pkg.tar.zst) in Downloads, or pass their directory with `--source`.

```sh
python3 gemini-linux.py --offline --build-only
python3 gemini-linux.py --check
python3 gemini-linux.py --test
```

## Using the app

- Choose **Аккаунт** to sign in or switch accounts and **К чату** to return to the chat. The app keeps its own session. The launcher accepts `--login`, `--chat` and `--open-settings`.
- **Alt+G** opens the main window. Select **Alt+Space** in settings if available. Wayland shortcuts depend on the desktop environment.
- **Свернуть в трей** hides the main window and stops sharing. Click the tray icon to restore the window. Use **Ctrl+Q** or the tray exit action to quit.
- On a blank Wayland window, exit the app and try `gemini-linux --x11` or `./Gemini-Linux/gemini --x11` with XWayland.

## Screen sharing on Plasma

1. Click **Share screen** and choose one window or monitor in KDE. Gemini receives a preview of that source at this point.
2. Select its thumbnail under **Select windows**, then click **Continue**.
3. Click **Остановить показ** to stop or change sources. Use that button if you cancel the Gemini dialog after confirming in KDE.

The helper processes frames in memory on demand. It does not record system audio. An idle preview closes after 60 seconds. After a frame request, the idle timeout is 90 seconds. Selection requires a new portal session each time. If the picker is empty, check PipeWire, `gst-plugin-pipewire`, `gst-plugins-base-libs`, `python-gobject` and the KDE portal.

The Windows updater, automatic startup, Windows file integration and dictation into other apps are disabled. Upgrades are manual. The target environment is CachyOS x86_64 with KDE Plasma. Other distributions and desktop environments may require additional work.

## License

The [MIT license](LICENSE) covers this project's original work, including the builder, Linux integration, tests and documentation. Gemini, Google artwork, Electron and other third-party components retain their [own terms](NOTICE.md).
