# Project and upstream components

This project is independent of Google. Google does not develop, endorse or
support this port. The name Gemini identifies the application it adapts.
Gemini and Google are trademarks of Google LLC.

The MIT license covers the original work of the Gemini Linux contributors,
including the builder, Linux adapters, packaging scripts, tests and documentation.
See LICENSE in the source tree or LICENSE.linux in the assembled application.
Third-party code, including upstream fragments referenced by the patches,
artwork, trademarks and application resources remain subject to their own terms.

The source tree contains a builder, compatibility changes, Linux integrations,
tests and packaging instructions. It contains no Gemini installer, complete
Gemini client, extracted artwork or Electron distribution. The builder checks
and extracts Google's Gemini Desktop 1.27.4 installer and the Arch Linux
Electron 44.11.2 package locally. It does not execute the Windows installer.

The assembled application includes Google software and artwork. Google’s terms
apply to the service and its software. This project grants no rights to
redistribute those components. The locally built Arch package is for local use.
Keep the installer, binary packages and assembled directories out of source releases.

Electron's license and Chromium's third-party notices are included in the
assembled tree at `lib/LICENSE` and `lib/LICENSES.chromium.html`.
