# Gemini Desktop for Linux

[Русский](README.md) · [MIT](LICENSE) · [Third-party components](NOTICE.md)

An unofficial port of **Gemini Desktop 1.27.4** for **Arch Linux and CachyOS** on x86_64. The builder extracts the original Windows application resources and runs them on Electron 44.11.2 for Linux. It requires neither Wine nor a Gemini API key.

This project is independent of Google. Google does not develop, endorse or support this port.

## Features

- Chat and voice input in a dedicated window with a Russian interface.
- In-app Google sign-in and account switching. The client keeps its session separate from the browser.
- Single-window or monitor sharing through the KDE Plasma picker and PipeWire. Hiding the window in the tray ends the sharing session.
- A system tray icon, configurable keyboard shortcuts and quick actions in the KDE application menu.

## Compatibility and limitations

The port has been tested on CachyOS with KDE Plasma and Wayland. It also offers an XWayland launch mode. Both a portable build and a pacman package are available.

Gemini requires an internet connection. Features depend on the Google account. Screen sharing provides frames on demand without system audio. Updates are manual.

## License

The [MIT license](LICENSE) covers the project's original code and documentation. Gemini, Google artwork, Electron and other third-party components retain their [own terms](NOTICE.md).
