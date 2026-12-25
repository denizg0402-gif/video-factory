#!/bin/bash
# save.sh "message" path...   Commits these files (deleted ones too) and pushes them. When another job pushed at the same moment it
# tries again (six times). Until 24 Dec 2026 every workflow had one single try: a lost race or one changed file beside it, and the
# memory of the day was gone without a word.
msg=$1; shift
git config user.name "video-factory"
git config user.email "bot@users.noreply.github.com"
files=()
valid() { python3 -I -c 'import json,sys; json.load(open(sys.argv[1], encoding="utf-8"))' "$1" 2>/dev/null; }
# a memory file that was cut off while it was written (a full disk, a stopped job) must never be saved: every later run would
# stumble over it, for ever. The last good version stays.
while read -r f; do
  if [ -f "$f" ] && ! valid "$f" && git cat-file -e "HEAD:$f" 2>/dev/null; then
    echo "::warning title=Damaged file::$f was not readable, the last good version stays"; git checkout -q HEAD -- "$f"
  fi
done < <(git ls-files -m -- "$@" | grep '\.json$')
for f in "$@"; do
  if [ -e "$f" ] || [ -n "$(git ls-files -- "$f")" ]; then git add -A -- "$f"; files+=("$f"); fi
done
if git diff --cached --quiet; then echo "nothing new to save"; exit 0; fi
git commit -qm "$msg" || exit 1
ours=$(git rev-parse HEAD)
for k in 1 2 3 4 5 6; do
  if git pull -q --rebase --autostash -X theirs; then
    # two jobs changed the same memory file: a mixture that is no valid JSON is replaced by our version
    for f in $(git diff --name-only "$ours^" "$ours" -- '*.json'); do
      if [ -f "$f" ] && ! valid "$f"; then
        echo "::warning title=Merged file repaired::$f"; git checkout -q "$ours" -- "$f"; git commit -qm "$msg (repaired)" || true
      fi
    done
    if git push -q; then echo "saved"; exit 0; fi
  else
    git rebase --abort 2>/dev/null
  fi
  sleep $((${SAVE_PAUSE:-6} * k))
done
echo "::error title=Not saved::$msg could not be pushed after six tries"
exit 1
