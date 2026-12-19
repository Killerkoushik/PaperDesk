"""Exercise the fixture collector through the dashboard projection and local alerts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import Counter
import json
import sqlite3
from contextlib import closing

from campaign import offline_market as market, news
from dashboard import stream
from .health import Health
from .notify import local

def require(value,msg):
    if not value:
        raise RuntimeError(msg)


def malformed(job,now):
    status,body,latency,header=market.fixture(job,now)
    if job.stream=='baseline' and job.pair==market.PAIRS[0]:
        slot=(job.slot-market.START)//market.MINUTE
        if slot==4:
            body='{broken'
        elif slot in (5,6):
            fields=json.loads(body)
            if slot==5:
                fields['new_field']=True
            else:
                del fields['timestamp']
            body=json.dumps(fields)
    return status,body,latency,header


def check(root):
    raw=root/'raw'
    market.run(raw,minutes=9,faults=True,transport=malformed)
    path=root/'observed.db'
    receiver=local(root/'receipts')
    notices=Counter()
    states={}
    with Health(root) as health,stream.Store(path,market.POLICY) as db:
        for row in market.read(raw):
            with db.db:
                db._ingest(row)
            t=row['received']
            if row['kind']=='clock':
                health.alarm('clock',None if row['success'] else 'critical',t)
            if row['kind']=='book' and row['stream']=='baseline':
                view=stream.snapshot(path,t)
                health.inspect(view,t)
                if row['pair']==market.PAIRS[0]:
                    minute=(row['slot']-market.START)//market.MINUTE
                    d=view['markets'][row['pair']]
                    states[minute]=d['quality']
                    if not row['success']:
                        require('costs' not in d and 'bids' not in d,'invalid data exposed')
            if not row['success']:
                notices[row['reason']]+=1
            health.deliver(receiver,t)
        require([states[i] for i in (0,1,4,5,6,8)]==['valid','invalid','invalid','degraded','invalid','valid'],
                f'fault visibility mismatch {states}')
        require(all(notices[r] for r in ('HTTP 429','HTTP 503','open circuit','crossed')),
                'missing transport evidence')
        with closing(sqlite3.connect(':memory:')) as conn:
            lab=news.Desk(conn)
            for receipt in news.fixtures():
                lab.ingest(receipt)
            future=news.NOW+40*news.M
            silent=lab.snapshot(future)
            unknown=any(v['state']=='UNKNOWN' for v in silent['veto'].values())
            require(unknown,'silent feed granted clearance')
            health.alarm('news','critical' if unknown else None,future)
            health.deliver(receiver,future)
    alerts=[json.loads(p.read_text()) for p in (root/'receipts').glob('*alert.json')]
    codes={a['code'] for a in alerts if a['state']=='open'}
    require({'market','quality','clock','news'}<=codes,'missing local alert')
    return dict(eligible=False,source='synthetic',quality_by_minute=states,
                local_alert_codes=sorted(codes),notifications=len(alerts),
                external_deliveries=0,failed_attempts=sum(notices.values()))


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        print(json.dumps(check(Path(tmp)),indent=2))
