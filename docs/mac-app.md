# The macOS app

Toksnip for macOS is a small menu bar app. It runs the same web app and API as the website, on
this Mac only, and adds one keyboard shortcut that shortens the text you type or select in any app.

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

## What the shortcut takes

1. If text is selected, the selection. The app presses ⌘C, reads the text and puts the clipboard back.
2. If nothing is selected, the text box the cursor is in (`desktop/TextBox.swift`), read through the
   Accessibility permission. It is not selected or changed until the user chooses "Use Short".
   Just before that, the app checks that the box still holds the same text. If not, it copies instead.
3. If the box is empty, or its text has nothing to shorten, a long text on the clipboard (1,500 characters
   or more). "Use Short" then pastes the short text at the cursor. This is the way to add a document in chat
   apps that turn a long paste into an attachment: the shortcut stands in for ⌘V. When the box has text of
   its own, "Clipboard Instead" (Tab) switches to the document. A short question typed in the box is used to
   choose which parts of the document to keep. Text that a password manager marks as secret is never read.
4. If the box is not safe to take whole, nothing happens except a message that asks for a selection.
   That is the case for password boxes, windows that show a file, known document and code editors, document
   websites such as Google Docs, and more than 10,000 characters outside the known AI chats. In those chats
   the box is always the prompt, so the limit is 200,000. Apps built on Chromium report only the first 10,000
   characters of a box, so for a longer prompt the app selects everything and copies it instead. The lists are in `TextBox.swift`.

Without the Accessibility permission the shortcut reads the clipboard. In terminals it needs a
selection and only offers Copy.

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
- Signing in is optional and adds the account's website and API totals. Signing in does not send
  this Mac's counts.
- `TOKSNIP_STATS=off` stops counting, and `TOKSNIP_STATS_DB` moves the file.

## Sign-in

1. "Sign in with your browser" opens `toksnip.com/account?connect=mac&state=…&name=…` through
   `ASWebAuthenticationSession` (`desktop/Account.swift`). `state` is a new random code each time.
2. The person signs in there and presses "Connect this Mac". The page makes an ordinary API key named
   "Mac app: <Mac name>" and opens `toksnip://connected?state=…&key=…&email=…`. macOS gives that address
   only to the session that asked. The app ignores an answer with another `state`.
3. The key is kept in the Keychain and handed to the local server, which holds it in memory
   (`desktop/account.py`). It is used for `GET /v1/usage`, `GET /v1/plan` and
   `DELETE /v1/key` on toksnip.com only.
4. "Sign out" ends the key on the server and removes it from the Keychain. Offline, it is only removed
   from the Mac, and the app says to revoke it on the account page.

The key can also call `/v1/compress` and takes one of the account's 10 places. A stats-only key needs a
new database column. The website and API changes must be live before an app with sign-in is released.

Because each build has a new ad-hoc signature, macOS can ask for the Keychain password after an update.
A Developer ID signature removes that.

## Plans and payment

The Plan page shows the account's plan, this month's API use and the paid plans with their prices. Shortening
text in the app is free without a limit: a plan only raises the monthly API allowance.

- The app never takes a payment. "Choose Pro", "Choose Team" and "Manage billing" open
  `toksnip.com/account?plan=pro`, `team` or `manage` in the browser. The person signs in there and pays on the
  provider's own page. The Mac's key cannot start a checkout or cancel a plan.
- After "Choose", the app asks for the plan every 10 seconds for up to 20 minutes, and whenever its window
  comes to the front, so the new plan appears without a restart.
- Which plans can be bought comes from toksnip.com each time (`GET /billing/plans`, or `GET /v1/plan` when
  signed in). While checkout is closed the app says "Coming soon" and has no buy button. Opening checkout on
  the website opens it in every installed app, without an update.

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
`v` followed by that version, for example `v0.4.0`.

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
- [ ] With Accessibility: the preview offers Use Short, Copy Short and Keep Long.
- [ ] With Accessibility and nothing selected: in ChatGPT, Claude (website and app), Slack and Mail, type a
      prompt and press the shortcut. The preview says "the whole text box" and shows exactly what was typed.
- [ ] Return then replaces the whole box, once. ⌘Z brings the typed text back.
- [ ] In Claude and ChatGPT: copy a long document, click in the empty box and press the shortcut. Return pastes the
      short version. With a question typed first, Tab switches to the document.
- [ ] K and Esc leave the text and the cursor where they were.
- [ ] Nothing selected in TextEdit, Notes, Word, Google Docs or VS Code: only a message, no preview.
- [ ] After removing and re-adding Toksnip in Accessibility (the step after an update), the
      shortcut replaces text again.

Preview choices
- [ ] Return replaces the selected text. Undo (⌘Z) in the app restores the original.
- [ ] ⌘C copies the compressed text and leaves the document unchanged.
- [ ] Esc closes the preview and leaves the document unchanged.
- [ ] The preview shows the original and the compressed text side by side, tokens before and after, and the
      percentage saved.

Terminal
- [ ] In Terminal and in iTerm, selected text is not replaced. The preview offers Copy Short, and Copy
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

Sign-in
- [ ] Settings → "Sign in with your browser" opens the default browser on "Connect your Mac". Try Safari
      and Chrome.
- [ ] After Connect, the app comes to the front and Settings shows the email address.
- [ ] Closing the browser page instead leaves the app signed out, with no error.
- [ ] Stats has "Everything", "This Mac" and "Website and API". Quit and open the app: still signed in.
- [ ] Sign out: the key is gone from API keys on the website.

Window closed and quit
- [ ] Close the app window. The shortcut still works, and the menu bar icon is still there.
- [ ] Quit from the menu bar icon. The shortcut stops working, and no `toksnip-api` process is left
      running (check with Activity Monitor).
- [ ] Opening the app again starts the local server again without asking for the shortcut.

## Files

- `desktop/Info.plist`: name and version.
- `desktop/build-macos.sh`: builds `desktop/dist/Toksnip.app`.
- `desktop/make-dmg.sh`: makes the disk image and its checksum.
- `desktop/Shortcut.swift`, `desktop/TextBox.swift`, `desktop/PreviewPanel.swift`: the shortcut, reading a text box, and
  the preview.
- `desktop/server.py`: the local server the app starts.
- `desktop/stats_api.py`: its Stats, Activity and Settings routes.
- `desktop/Account.swift`, `desktop/account.py`: browser sign-in, and reading the account's totals.
- `.github/workflows/mac-app.yml`: builds on pull requests, manual runs and releases.
- `backend/tests/test_desktop_server.py`: tests the session check of `desktop/server.py`.
- `backend/tests/test_desktop_stats.py`: tests the counts and the `/local/` routes.
