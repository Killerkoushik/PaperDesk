"""End-to-end fixture campaign. No external endpoints or machine settings."""
import argparse
from collections import Counter
from contextlib import closing
from pathlib import Path
import json
import os
import sqlite3
import tempfile

from campaign import offline_market as market, news
from dashboard import stream
from desk.fixtures import encode,digest
from desk.market import PAIRS

from .health import Health,status
from .notify import local
from .backup import backup,restore


def require(condition,message):
    if not condition:
        raise ValueError(message)


def run(root,history_days=585):
    root.mkdir(mode=0o700,parents=True,exist_ok=False)
    data=root/'data'
    raw=data/'archive'
    start=news.NOW
    report=market.run(raw,12,start=start,history_days=history_days,faults=True)
    anchor=market.sha(raw/'manifest.json')
    require(all(report['historical_hours'][p]==24*history_days for p in PAIRS),'incomplete history')
    (root/'market.sha256').write_text(anchor)
    path=data/'observed.db'
    now=start
    errors=Counter()
    with stream.Store(path,market.synthetic_policy(start)) as store, Health(data) as health:
        with store.db:
            for row in market.read(raw,anchor):
                now=max(now,row['received'])
                store._ingest(row)
                if row['quality']!='VALID':
                    errors[row['reason']]+=1
                    code='clock' if row['kind']=='clock' else 'quality'
                    health.alarm(code,'warning',now)
        original=store.digest()
        health.beat(now)
        health.inspect(stream.snapshot(path,now),now)
        health.monitor(now+91000)
        require(status(data,now+91000)['state']=='offline','missing heartbeat not detected')
        health.deliver(local(root/'receipts'),now+91000)
        health.beat(now+92000)
        health.deliver(local(root/'receipts'),now+92000)
    require(errors,'failure injection absent')
    # A separate DB built from the sealed archive must have identical table contents.
    with tempfile.TemporaryDirectory() as tmp:
        rebuilt=Path(tmp)/'observed.db'
        with stream.Store(rebuilt,market.synthetic_policy(start)) as clone,clone.db:
            for row in market.read(raw,anchor):
                clone._ingest(row)
            require(clone.digest()==original,'replay drift')
        with stream.Store(rebuilt,market.synthetic_policy(start)) as clone:
            require(clone.digest()==original,'persistence drift')
    with closing(sqlite3.connect(path)) as db:
        coverage={p:db.execute('SELECT count(DISTINCT slot) FROM quotes WHERE baseline AND pair=?',(p,)).fetchone()[0] for p in PAIRS}
    require(all(coverage[p]==sum(report['coverage'][p]) for p in PAIRS),'coverage mismatch')
    quotes=list(news.observed_rows(path,now))
    require(quotes,'empty observed inputs')
    # A short market archive cannot supply full outcome windows. No synthetic fill-in.
    limited=news.build(data/'news',list(news.fixtures()),quotes,now)
    require(not any(s['status']=='Complete' for s in limited['studies']),'incomplete event falsely scored')
    rich=news.demo(root/'news-demo')
    require(any(s['status']=='Complete' for s in rich['studies']),'control study missing')
    seal=backup(data,root/'backup',rehearsal=True)
    (root/'backup.sha256').write_text(seal)
    with tempfile.TemporaryDirectory() as tmp:
        restored=Path(tmp)/'restored'
        restore(root/'backup',restored,seal)
        market.verify(restored/'archive',anchor)
        require(news.load(restored/'news')==limited,'restored news mismatch')
        with stream.Store(restored/'observed.db',market.synthetic_policy(start)) as copy:
            require(copy.digest()==original,'restored market mismatch')
    findings=dict(source='synthetic',eligible=False,history_days=history_days,
                  historical_hours=report['historical_hours'],attempts=report['attempts'],
                  market_sha256=anchor,coverage=coverage,slots=12,failures=errors,
                  observed_digest=original,rebuilt=True,restored=True,
                  news_digest=digest(encode(limited)),short_studies=Counter(s['status'] for s in limited['studies']),
                  long_studies=Counter(s['status'] for s in rich['studies']),
                  local_notifications=len(list((root/'receipts').glob('*-alert.json'))))
    (root/'report.json').write_text(json.dumps(findings,indent=2)+'\n')
    return findings


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--history-days',type=int,default=585)
    args=parser.parse_args()
    os.umask(0o077)
    print(json.dumps(run(args.root,args.history_days),indent=2))
