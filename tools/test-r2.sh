#!/usr/bin/env bash
# Run against a new extraction only. No deployment, web server or external alerting.
set -euo pipefail
umask 077
case "${1:-}" in ''|--full) ;; *) echo 'Usage: bash tools/test-r2.sh [--full]' >&2; exit 2;; esac
base=$(cd -- "$(dirname -- "$0")/.." && pwd)
zip=PaperDesk-v3.3-offline-r2.zip
cd "$base/dist"
echo "b01f9d952f89cc6ccb5ed4d3c3bf139a52e5cf7976cf0f5a7d0a6945accfb1af  $zip" | sha256sum -c -
sha256sum -c "$zip.sha256"
work=$(mktemp -d "$base/dist/r2-check.XXXXXXXX")
echo "Test directory: $work"
trap 'echo "Stopped at line $LINENO. See $work for partial results." >&2' ERR
unset PYTHONPATH
python3 -B -m zipfile -e "$zip" "$work"
cd "$work/PaperDesk"
sha256sum --quiet -c SHA256SUMS
echo 'Package contents verified'
python3 -B -m dashboard --export ../export.html
cmp PaperDesk.html ../export.html
python3 -B -m campaign audit verification/campaign/observation > ../audit.json
python3 -B -m operations.faults | tee ../faults.json
python3 -B -m operations.recovery | tee ../recovery.json
python3 -B -m operations.clockcheck > ../clock.json || {
  code=$?
  if [[ $code != 1 ]]; then exit "$code"; fi
}
cat ../clock.json
echo 'Running the 585-day rehearsal'
python3 -B -m operations.rehearse ../run | tee ../integration.json
anchor=$(cat ../run/market.sha256)
python3 -B -m campaign.offline_market ../run/data/archive --verify --expected "$anchor" > ../archive.txt
python3 -B -m campaign.news ../run/data/news --verify
python3 -B -m campaign.news ../run/news-demo --verify
python3 -B -m operations.backup restore ../run/backup ../restored --anchor "$(cat ../run/backup.sha256)"
python3 -B -m campaign.offline_market ../restored/archive --verify --expected "$anchor" > ../restored.txt
cmp ../archive.txt ../restored.txt
python3 -B - <<'PY'
import json, sqlite3
from pathlib import Path
from contextlib import closing
def read(name):
    return json.loads(Path(name+'.json').read_text())
for name in ('integration','faults'):
    if read('../'+name)!=read('verification/'+name):
        raise SystemExit(name+' differs from packaged reference')
books=read('../audit')['terminal']
if len(books)!=4 or any(b['level']!='R1' or b['trades'] for b in books.values()):
    raise SystemExit('Unexpected campaign outcome')
for folder in ('../run/data','../restored'):
    for db in ('observed.db','health.sqlite','news/news.db'):
        with closing(sqlite3.connect('file:'+folder+'/'+db+'?mode=ro',uri=True)) as conn:
            if conn.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
                raise SystemExit('SQLite integrity failed for '+folder+'/'+db)
clock=read('../clock')['state']
if clock=='unverified':
    print('WARNING: host clock unverified. Keep this separate from offline test results.')
elif clock!='within_limit':
    raise SystemExit('Unexpected clock result')
print('Offline integration checks passed')
PY
if [[ ${1:-} == --full ]]; then
  python3 -B -m unittest -v 2>&1 | tee ../tests.txt
  grep -Fxq 'OK' ../tests.txt
  grep -q '^Ran 91 tests ' ../tests.txt
  echo 'All 91 tests passed'
fi
echo "Open $work/PaperDesk/PaperDesk.html"
printf 'For each dashboard terminal run\ncd %q\n' "$work/PaperDesk"
