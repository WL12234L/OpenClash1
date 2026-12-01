#!/bin/bash
set -u
export PATH=/usr/bin:/bin:/usr/sbin:/sbin:/usr/local/bin:/opt/homebrew/bin
unset PYTHONNOUSERSITE
REPO="$HOME/Library/Application Support/freenodes-sub"
LOG="$HOME/Library/Logs/freenodes-sub.log"
echo "===== $(date '+%Y-%m-%d %H:%M:%S') start =====" >> "$LOG"
cd "$REPO" || exit 1
/usr/bin/python3 build.py >> "$LOG" 2>&1 || { echo "build failed" >> "$LOG"; exit 1; }
git add clash.yaml
git -c user.name="cesheji4" -c user.email="cesheji4@users.noreply.github.com" \
    commit -q -m "chore: refresh nodes $(date '+%Y-%m-%d %H:%M')" || { echo "no change" >> "$LOG"; exit 0; }
TOKEN=$(tr -d '\n\r ' < "$HOME/.config/gh-auth/token")
git push -q "https://$TOKEN@github.com/cesheji4/free-nodes-sub.git" main >> "$LOG" 2>&1 \
  && echo "pushed ok" >> "$LOG" || echo "push failed" >> "$LOG"
echo "===== done =====" >> "$LOG"
