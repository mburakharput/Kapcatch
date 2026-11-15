# Kapcatch runtime installers — PackPilot contract

Kapcatch remains the application; PackPilot builds, signs and publishes. No key generation or release publishing is performed here.

## Full (offline) installer — default

The existing build script packages FFmpeg, FFprobe and Deno executables into the installer.
It does not need internet connectivity on the target computer. Do not change this default.
Run PackPilot's normal Windows build and packaging flow.

## Thin (online) installer — opt in

The smaller variant still contains Kapcatch, its native host, engine, extension,
and all necessary program libraries, but *excludes only* ffmpeg.exe, ffprobe.exe,
and deno.exe. At installation it scans the **Kapcatch installation directory and PATH-discoverable tools**
for exact SHA-256-pinned binaries and checks each executable runs. Compatible external
binaries are copied into Kapcatch's own directory without changing the originals. It shows
statuses and asks for permission before any downloads. Existing system copies
are never modified or removed; only binaries with the pinned exact hashes are
accepted. The first install normally needs all three downloads. Existing
system/PATH tools with a different hash are not trusted, even if the version
looks close; installing Kapcatch-local copies avoids breaking other software.

The PackPilot release build must supply a reviewed `runtime-assets.json`.
Use a *new* manifest for each version of the shipped runtime binaries; do not
obtain hashes from the same remote server at installation time. It needs
the following structure (PLACEHOLDERS ARE NOT PUBLISHABLE):

```json
{
  "schema": 1,
  "tools": {
    "ffmpeg": {
      "url": "https://github.com/OWNER/PROJECT/releases/download/TAG/ARCHIVE.zip",
      "sha256": "ARCHIVE_64_HEX_SHA256",
      "binary_sha256": "EXE_64_HEX_SHA256",
      "archive_entry": "ffmpeg/bin/ffmpeg.exe"
    },
    "ffprobe": {
      "url": "https://github.com/OWNER/PROJECT/releases/download/TAG/ARCHIVE.zip",
      "sha256": "ARCHIVE_64_HEX_SHA256",
      "binary_sha256": "EXE_64_HEX_SHA256",
      "archive_entry": "ffmpeg/bin/ffprobe.exe"
    },
    "deno": {
      "url": "https://github.com/OWNER/PROJECT/releases/download/TAG/deno-x86_64-pc-windows-msvc.zip",
      "sha256": "ARCHIVE_64_HEX_SHA256",
      "binary_sha256": "EXE_64_HEX_SHA256",
      "archive_entry": "deno.exe"
    }
  }
}
```

PackPilot must replace every placeholder with vetted, immutable HTTPS release
asset URLs and hashes matching the build's actual binaries. The build fails
closed if the pinned binary SHA does not match the staged executable. ZIP extraction
selects only the pinned entry. Setup uses these hashes again and fails closed on
download or binary verification failure.

The application is built separately. PackPilot can invoke either build step:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\build-windows.ps1 -Version 0.4.0-rc1 -AllowUnsignedLocalBuild
powershell -NoProfile -ExecutionPolicy Bypass -File .\installer\build-setup.ps1 -Version 0.4.0-rc1 -Mode both -RuntimeManifestPath C:\secure\runtime-assets.json
```

The first command creates a runnable dist directory without Setup. The second
creates both full and online Inno Setup installers using the *already built*
versioned dist. Omit -RuntimeManifestPath and use -Mode offline to build only the
full installer. -AllowUnsignedLocalBuild is strictly for local unsigned smoke
tests; PackPilot must inject the real public key and sign its release manifest
for production. Never recompile in the Setup stage.

**Install acceptance:** internet available, offline, connection dropped,
bad archive digest, bad executable digest, user declining downloads,
existing exact-match runtime, existing incompatible runtime, rollback on
failure, and Chrome/Edge Native Messaging must all be exercised on Windows.
The bundled manifest is only trustworthy when included inside the
PackPilot-controlled signed setup. Do not distribute an unsigned thin build
or a manifest with placeholder keys/URLs/hashes.

**Limitations:** This first-stage implementation displays a simple installer
status/consent dialog rather than a dedicated illustrated wizard page. Download
progress is not yet displayed as a per-tool graphical progress bar. Runtime
downloads happen after the main files are staged and before the existing
post-install SHA-256/engine-health gate.
