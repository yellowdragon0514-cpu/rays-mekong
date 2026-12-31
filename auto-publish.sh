#!/bin/bash
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
cd /Users/ray/rays-mekong || exit 1
if [ -n "$(git status --porcelain)" ]; then
  git add -A
  git commit -m "chore: update Rays Mekong research ($(date '+%Y-%m-%d %H:%M'))"
  git push origin main
fi
