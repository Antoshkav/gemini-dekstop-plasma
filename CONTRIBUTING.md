# Development and testing

The repository contains only the Linux integration and build tools. Keep generated clients, user profiles, installers, screen recordings and packages outside commits. The Git ignore rules use an explicit list of paths. Add new source paths to that list and inspect the staged diff.

## What runs where

| File | Role |
| --- | --- |
| [gemini-linux.py](gemini-linux.py) | Checks input hashes, reads the ASAR, applies unique patches to a pinned client, validates the output and creates a portable menu entry. |
| [linux/desktop.cjs](linux/desktop.cjs) | Handles Google return links, tray actions and shortcuts in Electron's main process. |
| [linux/screen-share.cjs](linux/screen-share.cjs) | Associates one portal session with its initiating Gemini view and stops it when the owner goes away. |
| [linux/portal.py](linux/portal.py) | Requests one non-persistent portal stream and produces PNG frames from PipeWire through GStreamer. |
| [PKGBUILD](PKGBUILD) | Builds a local pacman package from the complete checkout. |
| [linux/launcher.sh](linux/launcher.sh) | Starts the Linux runtime and supports the optional X11 mode. |

## Source checks

Run these in the repository root. The unit tests generate their own small archives and temporary menu directories. The local workflow definition contains the same checks and no publish job.

```sh
bash -n PKGBUILD
sh -n linux/launcher.sh
python3 -m compileall -q gemini-linux.py linux tests
python3 -B -m unittest discover -s tests -v
for script in linux/*.cjs tests/*.cjs; do node --check "$script"; done
desktop-file-validate linux/local.gemini.Linux.desktop
```

Node is only needed for standalone JavaScript syntax checks. The application and integration tests use the downloaded Linux runtime. On Arch, `desktop-file-validate` comes from `desktop-file-utils`.

## Integration tests

With both pinned inputs in Downloads, build in a fresh directory, then run the test suite.

```sh
python3 gemini-linux.py --offline --build-only --output ./test-client
python3 gemini-linux.py --test --output ./test-client
python3 -B tests/portal_test.py
```

The first test validates the complete file manifest and starts the patched main module with mocked Electron windows and an isolated profile. It exercises account navigation, origin checks, settings, tray actions, shortcuts, synthetic preview frames, session teardown and stale capture IDs. It does not log in to Google.

The portal test runs a private D-Bus session with its own PipeWire daemon, WirePlumber, a mock desktop portal and a moving GStreamer test pattern. It checks cancellation, file descriptor passing, preview size, frame changes and session closure. It requires `dbus`, `wireplumber`, `gstreamer`, `xdg-desktop-portal` and the screen-sharing dependencies in PKGBUILD. It never requests access to the user's display.

## Updating the pinned build

1. Verify the upstream versions, sources and SHA-256 digests independently. Keep the Python and Arch pins in sync.
2. Review the client entry point and every replacement in `adapt()`. Confirm each anchor occurs exactly once. Review permission checks, account routing, window lifecycle and screen-share shutdown.
3. Generate an output manifest in an isolated development directory. Review the changed file list and hashes before updating `MANIFEST_SHA256`. Keep the final checks enabled for all builds.
4. Build twice from clean directories, compare the manifests, validate the package with `makepkg` and run the integration tests. Manually check sign-in, chat, microphone access and sharing with a non-sensitive test window on Plasma.
5. For a source snapshot, use `git archive` on a reviewed commit. Keep locally generated application files and Arch packages out of release assets.

When reporting a problem, include the app version, distribution, desktop, display server, minimal reproduction and a short redacted error message. Remove personal data, authentication links, tokens and chat content. Avoid raw profiles and full diagnostic logs.
