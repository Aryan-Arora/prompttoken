# The macOS app

Toksnip for macOS is a small menu bar app. It runs the same web app and API as the website, on
this Mac only, and adds one keyboard shortcut that shortens the text you select in any app.

This page is for the maintainer: how the app is built, how the disk image is made and released,
and how to check a download. The manual test list at the end is for every change to the shortcut.

## What the app is

- Apple Silicon only (arm64), macOS 14 or newer.
- Contains its own copy of Python 3.13 and the libraries it needs. Nothing else has to be
  installed.
- Contains the rules, logs, query and auto compressors. It does not contain the AI word-pruning
  modes (`lm`, `question_lm`, `hybrid`); those need PyTorch, which the app leaves out to stay small.
- Runs its API on `127.0.0.1` with a port chosen at start. Other web pages cannot use it: each
  launch makes a new random key, requests need the matching cookie, and the Host and Origin headers
  must match.
- Keeps its data in `~/Library/Application Support/Toksnip`.

## Stats

The app opens on Stats: tokens saved over 7, 30 or 90 days, per day, per kind of text and per place.
Activity lists single runs, and Settings has the switches and "Clear stats". The menu bar shows
today's total beside the scissors.

- `backend/app/local_stats.py` keeps the counts in `stats.db` in the folder above: time, source, client,
  kind of text, token counts and warning codes. Never the text, a file name or a path. Rows older than
  a year are removed. The app sends none of it.
- The choice made with `toksnip share` (off by default) is kept in the same file. When it is on, the MCP
  server and the `toksnip` command send daily totals, and the app's runs are part of them. Settings then
  says so. "Clear stats" keeps that choice.
- `desktop/stats_api.py` adds the routes under `/local/` and counts the app's own runs. A shortcut run
  counts only when the user chooses Replace or Copy. A run in the app window always counts.
- The MCP server can write to the same file, so Claude Code and Cursor runs show up next to the app's.
- `TOKSNIP_STATS=off` stops counting, and `TOKSNIP_STATS_DB` moves the file.

## Building the app locally

You need a Mac with Apple Silicon, Xcode Command Line Tools (for `swift`, `xcrun` and `codesign`),
Node.js 22 and [uv](https://docs.astral.sh/uv/).

```sh
npm ci --prefix frontend
bash desktop/build-macos.sh
```

The script builds the web app, bundles Python, installs the packages, compiles the Swift code and
signs the result with an ad-hoc signature. It writes `desktop/dist/Toksnip.app`. A previous build
is moved aside, not deleted. If a step fails, the script prints where the incomplete bundle is.

To run the built app, open `desktop/dist/Toksnip.app`. Because the app is not signed with a
Developer ID, macOS blocks the first launch; see "Why the app is not signed" below.

## Making the disk image

```sh
bash desktop/make-dmg.sh
```

This takes `desktop/dist/Toksnip.app` and writes two files to `desktop/dist/`:

- `Toksnip-macos-arm64.dmg`, the disk image people download;
- `Toksnip-macos-arm64.dmg.sha256`, its SHA-256 checksum.

Check the checksum from that folder:

```sh
cd desktop/dist && shasum -a 256 -c Toksnip-macos-arm64.dmg.sha256
```

It should print `Toksnip-macos-arm64.dmg: OK`.

## Releasing the app

The app's version is `CFBundleShortVersionString` in `desktop/Info.plist`. The release tag must be
`v` followed by that version, for example `v0.3.0`.

1. Raise `CFBundleShortVersionString` and `CFBundleVersion` in `desktop/Info.plist`. Merge.
2. Optional: Actions → "Mac app" → Run workflow. This builds the disk image and keeps it as a
   workflow artifact, without touching any release.
3. Publish a GitHub release tagged `v<version>`. The "Mac app" workflow then:
   - stops if the tag does not match the version in `Info.plist`;
   - builds the app and the disk image on an Apple Silicon runner with macOS 15;
   - checks the checksum;
   - attaches `Toksnip-macos-arm64.dmg` and its `.sha256` file to the release, replacing any file
     with the same name.

Pull requests that change `desktop/` run the build as a check only. They have read-only
permissions and upload nothing.

**Keep the versions equal.** `publish.yml` runs on every published release too, and it requires the
tag to match the version in `backend/pyproject.toml`. Raise that version and the one in
`desktop/Info.plist` together. When they differ, one of the two workflows fails and uploads nothing.

**Latest release.** The download link is `https://github.com/Aryan-Arora/prompttoken/releases/latest/download/Toksnip-macos-arm64.dmg`.
It points at the newest published release that is not a pre-release. If that release has no disk
image attached (for example a release made only for the Python package), the link is broken until
the next app release.

## Checking a download

1. Download `Toksnip-macos-arm64.dmg` and `Toksnip-macos-arm64.dmg.sha256` into the same folder
   (the release page lists both under Assets).
2. Run `shasum -a 256 -c Toksnip-macos-arm64.dmg.sha256` in that folder. It must print `OK`.
3. Open the disk image, drag Toksnip into Applications, and open it from there.
4. Optional: check the version with `/usr/bin/plutil -extract CFBundleShortVersionString raw -o - /Applications/Toksnip.app/Contents/Info.plist`.

## Why the app is not signed

The app is signed with an ad-hoc signature (`codesign --sign -`), not with an Apple Developer ID,
and it is not notarized. Apple charges for a Developer ID certificate, and the owner has not bought
one yet. Without it, macOS blocks the first launch. To open the app:

1. Double-click Toksnip. macOS says it cannot be opened. Click Done.
2. Open System Settings → Privacy & Security. Scroll to the message about Toksnip and click
   Open Anyway. Confirm with your password or Touch ID.
3. Open Toksnip again and click Open.

Do not tell users to turn off Gatekeeper, or to run `spctl` or `xattr` commands. Those lower the
protection for every app on the Mac.

**Accessibility after an update.** The ad-hoc signature changes with every build. macOS can then
ask for the Accessibility permission again, or keep an entry that no longer works. Fix: in
System Settings → Privacy & Security → Accessibility, remove the old Toksnip entry, add Toksnip
again, and turn it on.

**What changes with a Developer ID.** With a paid Apple Developer membership the build would:

- sign the app with a "Developer ID Application" certificate instead of `-`;
- send the signed app to Apple for notarization (`xcrun notarytool submit ... --wait`) and staple the
  ticket (`xcrun stapler staple`);
- need the certificate and the notarization credentials as GitHub secrets, used only in the release
  job, and an environment that requires approval.

Users would then double-click to open the app with no warning. The Accessibility entry would also
survive updates, because the signing identity stays the same. None of this is in the build yet.

## Manual test checklist for the shortcut

Run this list on a real Mac before each release that touches `desktop/`. Use a clean user account
or delete `~/Library/Application Support/Toksnip` first to test the first run.

First run
- [ ] The app asks for a shortcut. The suggestion is ⌘⇧K.
- [ ] Pressing a key without ⌘, ⌃ or ⌥ is refused with a message.
- [ ] The chosen shortcut is kept after quitting and opening the app again.

Changing the shortcut
- [ ] Menu bar icon → "Change Shortcut…" opens the same window.
- [ ] The new shortcut works in another app, and the old one no longer does.
- [ ] Cancelling the change keeps the old shortcut working.

Shortcut already used
- [ ] Choosing a shortcut another app uses is refused or warned about, and the previous shortcut
      keeps working.

Accessibility
- [ ] Without Accessibility: select text, press the shortcut. The preview shows Copy only, and
      Copy puts the shorter text on the clipboard.
- [ ] Without Accessibility: copy text first, then press the shortcut. The preview opens with the
      clipboard text.
- [ ] With Accessibility: the preview offers Replace, Copy and Cancel.
- [ ] After removing and re-adding Toksnip in Accessibility (the step after an update), the
      shortcut replaces text again.

Preview choices
- [ ] Return replaces the selected text. Undo (⌘Z) in the app restores the original.
- [ ] ⌘C copies the compressed text and leaves the document unchanged.
- [ ] Esc closes the preview and leaves the document unchanged.
- [ ] The preview shows the original, the compressed text, tokens before and after, and the
      percentage saved.

Terminal
- [ ] In Terminal and in iTerm, selected text is not replaced. The preview offers Copy, and Copy
      then paste works.
- [ ] Claude Code in a terminal: the same as Terminal.

Full-screen app
- [ ] In a full-screen app (for example a full-screen browser), the shortcut opens the preview on
      top of the app.

Clipboard
- [ ] Copy something, use the shortcut and choose Cancel. The clipboard still holds what it held
      before.
- [ ] The same check after Replace and after Copy from the preview.

Stats
- [ ] Copy or Replace from the preview adds to the number beside the scissors. Cancel does not.
- [ ] The number and the first menu line match "today" on the Stats page.
- [ ] Settings: the menu bar switch hides and shows the number at once. "Clear stats" removes it.
- [ ] Menu bar icon → "Open Stats" opens the window on Stats, also when the window was closed.

Window closed and quit
- [ ] Close the app window. The shortcut still works, and the menu bar icon is still there.
- [ ] Quit from the menu bar icon. The shortcut stops working, and no `toksnip-api` process is left
      running (check with Activity Monitor).
- [ ] Opening the app again starts the local server again without asking for the shortcut.

## Files

- `desktop/Info.plist`: name and version.
- `desktop/build-macos.sh`: builds `desktop/dist/Toksnip.app`.
- `desktop/make-dmg.sh`: makes the disk image and its checksum.
- `desktop/server.py`: the local server the app starts.
- `desktop/stats_api.py`: its Stats, Activity and Settings routes.
- `.github/workflows/mac-app.yml`: builds on pull requests, manual runs and releases.
- `backend/tests/test_desktop_server.py`: tests the session check of `desktop/server.py`.
- `backend/tests/test_desktop_stats.py`: tests the counts and the `/local/` routes.
