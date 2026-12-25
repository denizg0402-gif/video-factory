#!/bin/bash
# save.sh: two jobs push at the same moment, a deleted file, an unsaved change beside it, a mixture that is no JSON.
S=$(cd "$(dirname "$0")/.." && pwd)/save.sh; D=$(mktemp -d); export SAVE_PAUSE=0 GIT_CONFIG_GLOBAL=/dev/null; fail=0
ok() { if [ "$1" = 0 ]; then echo "PASS $2"; else echo "FAIL $2"; fail=1; fi; }
git init -q --bare -b main "$D/hub"; git clone -q "$D/hub" "$D/a" 2>/dev/null; cd "$D/a"; git checkout -q -b main 2>/dev/null
git config user.name t; git config user.email t@t; mkdir rescue; echo '{"n": 1}' > state.json; echo x > rescue/old.jpg; echo one > other.txt; git add -A; git commit -qm start; git push -q -u origin main
git clone -q "$D/hub" "$D/b"
cd "$D/b"; echo two > new.txt; bash "$S" "b first" new.txt >/dev/null; ok $? "a simple save"
cd "$D/a"; echo '{"n": 2}' > state.json; rm rescue/old.jpg; echo changed > other.txt; bash "$S" "a second" state.json missing.json rescue >/dev/null
ok $? "saved although somebody else pushed before and another file has unsaved changes"
[ "$(git show origin/main:state.json)" = '{"n": 2}' ] && [ -z "$(git ls-tree origin/main rescue/)" ] && [ "$(git show origin/main:other.txt)" = one ]; ok $? "the change and the deletion arrived, the other file did not"
bash "$S" "nothing" state.json | grep -q "nothing new"; ok $? "nothing to do is no error"
cd "$D/b"; git pull -q; printf '{\n "a": 1,\n "b": 2,\n "c": 3\n}\n' > state.json; bash "$S" "b" state.json >/dev/null; cd "$D/a"; git checkout -q other.txt; git pull -q
cd "$D/b"; printf '{\n "a": 1,\n "b": 2,\n "c": 3,\n "d": 4\n}\n' > state.json; bash "$S" "b adds" state.json >/dev/null
cd "$D/a"; printf '{\n "a": 1,\n "b": 2\n}\n' > state.json; bash "$S" "a removes" state.json >/dev/null; ok $? "two different changes of one file"
git show origin/main:state.json | python3 -c 'import json,sys; json.load(sys.stdin)'; ok $? "what is saved is valid JSON"
printf '{"n": 1, "cut' > state.json; echo '{"k": 1}' > second.json; bash "$S" "a cut off file" state.json second.json | grep -q "Damaged file"; ok $? "a file that was cut off is noticed"
git show origin/main:state.json | python3 -c 'import json,sys; json.load(sys.stdin)' && python3 -c 'import json; json.load(open("state.json"))' && [ "$(git show origin/main:second.json)" = '{"k": 1}' ]; ok $? "its last good version stays, the other file is saved"
rm -rf "$D/hub"; echo '{"n": 9}' > state.json; bash "$S" "no hub" state.json 2>/dev/null | grep -q "::error"; ok $? "a save that is not possible says so"
rm -rf "$D"; exit $fail
