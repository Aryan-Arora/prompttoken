#!/bin/bash
mkdir -p shots build/src; cp desktop/{TextBox,Shortcut,PreviewPanel,HotKey}.swift probe/main.swift build/src/
sed -i '' 's/private let noticeLabel/let noticeLabel/' build/src/PreviewPanel.swift
swiftc -swift-version 5 -target arm64-apple-macosx14.0 build/src/*.swift -o build/probe || exit 1
python3 probe/server.py & sleep 1
LONG=$(python3 -c "print('The quarterly report covers sales in India and what changed since March. '*40)")
one(){ # name bundle case action clip
 echo; echo "=== $1 $3 $4 $5"; if [ "$5" = long ]; then printf "%s" "$LONG" | pbcopy; else printf CLIPBOARD-BEFORE | pbcopy; fi
 sleep 4; perl -e 'alarm 25; exec @ARGV' ./build/probe "$2" "$4" "shots/$1-$3-$4$5.png" 2>&1; echo "exit $?"; echo "page: $(curl -s "http://127.0.0.1:8765/state=$3" | cut -c1-900)"; }
B="http://127.0.0.1:8765/?c="
CASES=("ta diag" "ta esc" "ta return" "tasel return" "ta3 keep" "ce keep" "ce return" "cerole return" "cesel return" "long return" "empty return" "ph return" "ph2 return long" "empty2 return long" "ta2 tab long" "pw return")
case "$1" in
chrome) "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --no-first-run --no-default-browser-check --user-data-dir=/tmp/chr "${B}ta" >/dev/null 2>&1 & sleep 10
 for x in "${CASES[@]}"; do set -- $x; open -a "Google Chrome" "$B$1&n=$RANDOM"; one chrome com.google.Chrome $1 $2 $3; done;;
safari) for x in "${CASES[@]}"; do set -- $x; open -a Safari "$B$1&n=$RANDOM"; sleep 2; one safari com.apple.Safari $1 $2 $3; done;;
electron) mkdir -p el; (cd el; npm init -y >/dev/null; npm i electron 2>&1 | tail -2; echo "const{app,BrowserWindow}=require('electron');app.whenReady().then(()=>{const w=new BrowserWindow({width:900,height:700});w.loadURL(process.argv.find(x=>x.startsWith('http')));app.focus({steal:true})})" > index.js)
 (cd el; npx electron --version 2>&1 | tail -3; ls node_modules/electron node_modules/electron/dist | head -30)
 APP=$(find "$PWD/el" ~/Library/Caches -name Electron.app -maxdepth 7 2>/dev/null | head -1); echo "app $APP"
 for x in "${CASES[@]}"; do set -- $x; open -n "$APP" --args "$PWD/el" "$B$1"; sleep 5; one electron com.github.Electron $1 $2 $3; pkill -x Electron; sleep 1; done;;
claude) brew install --cask claude 2>&1 | tail -2; /usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' /Applications/Claude.app/Contents/Info.plist
 open /Applications/Claude.app; sleep 40; one claude com.anthropic.claudefordesktop d0 diag; one claude com.anthropic.claudefordesktop none none; one claude com.anthropic.claudefordesktop none2 return long; screencapture -x shots/claude-app.png
 osascript -e 'tell application "TextEdit"' -e activate -e 'make new document with properties {text:"Could you please help me write this, thank you."}' -e 'end tell'; one textedit com.apple.TextEdit none return;;
esac

kill $(jobs -p) 2>/dev/null; pkill -f server.py; pkill 'Google Chrome'; exit 0
