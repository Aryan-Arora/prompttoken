#!/bin/bash
ID=com.toksnip.app
mkdir -p shots; python3 probe/server.py & sleep 1
HEX=$(printf '{"keyCode":40,"modifiers":768}' | xxd -p | tr -d '\n'); defaults write $ID ToksnipHotKey -data $HEX
hdiutil attach -nobrowse desktop/dist/Toksnip-macos-arm64.dmg | tail -1; ls /Volumes/Toksnip*; cp -R /Volumes/Toksnip*/Toksnip.app /Applications/
shot(){ screencapture -x shots/$1.png; sips -Z 1400 shots/$1.png >/dev/null; }
st(){ echo "page $1: $(curl -s "http://127.0.0.1:8765/state=$1" | cut -c1-1500)"; }
k(){ osascript -e "tell application \"System Events\" to $1"; }
/Applications/Toksnip.app/Contents/MacOS/Toksnip > shots/app.log 2>&1 & APP=$!
sleep 25; shot e0-window
B="http://127.0.0.1:8765/?c="
echo "== typed prompt, Return"; printf CLIP | pbcopy; open -a Safari "${B}ta"; sleep 12; k 'keystroke "k" using {command down, shift down}'; sleep 6; shot e1-preview; k 'key code 36'; sleep 3; shot e1-after; st ta; echo "clip: $(pbpaste | head -c 80)"
echo "== undo"; k 'keystroke "z" using command down'; sleep 2; st ta
echo "== document from clipboard, then K"; python3 - <<'P' | pbcopy
print(("Acme Travel Policy. Employees must book flights at least 14 days in advance. The policy applies to all full-time staff in India and Singapore.\n\nMeals are reimbursed up to 1,500 rupees per day. Receipts are required for every meal above 300 rupees. Alcohol is not reimbursed.\n\nHotels must cost less than 6,000 rupees per night unless a manager approves. Please note that it is important to remember that the travel desk is closed on public holidays.\n\nTaxis are allowed after 9 pm. Trains should be used for journeys under 300 km. The finance team pays claims within 21 days of submission.\n\n")*4)
P
open -a Safari "${B}empty3"; sleep 5; k 'keystroke "k" using {command down, shift down}'; sleep 6; shot e2-preview; k 'key code 40'; sleep 2; st empty3
echo "== document, Return"; k 'keystroke "k" using {command down, shift down}'; sleep 6; k 'key code 36'; sleep 3; shot e2-after; st empty3
echo "== stats"; k 'set frontmost of (first process whose name is "Toksnip") to true'; sleep 3; shot e3-stats
ls -la ~/Library/Application\ Support/Toksnip; sqlite3 ~/Library/Application\ Support/Toksnip/stats.db '.schema' 'select * from runs' 2>&1 | tail -8
python3 -c "
import json,urllib.request" ; tail -20 shots/app.log
echo "== quit leaves nothing"; kill $APP; sleep 3; pgrep -fl toksnip-api || echo none
pkill -f server.py; exit 0
