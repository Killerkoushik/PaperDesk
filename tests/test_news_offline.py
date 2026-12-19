"""Generated examples only. The labels are independent of the demo feed."""
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from campaign.news import Desk,REGISTRY,PAIRS,H,M,DAY,NOW,demo,load,study,due,classify,observed_rows
from desk.fixtures import encode


def notice(s='Venue',**changes):
    return dict(title='Trading suspended for review',pair=PAIRS[0],url='fixture://'+s.lower()+'/a?source=feed')|changes


def metrics():
    positive=['Network outage reported','Chain halted','Trading paused','Deposits halted',
              'Withdrawals disabled','Trading suspended','Pair removal scheduled','Delisting announced',
              'Exchange hacked','Security incident','Validator exploit','Private key theft']
    negative=['No network outage','Security breach drill','Protocol upgrade','Hard fork','Scheduled maintenance',
              'Policy rate decision','Market prices changed','Rewards announced','Wallet transfer',
              'Denies security breach','Depeg observed','Trading volume rose']
    labels=[(coin+' '+title,expected) for coin in ('BTC','ETH','SOL')
            for expected,items in ((True,positive),(False,negative)) for title in items]
    counts=dict(tp=0,fp=0,tn=0,fn=0)
    for title,label in labels:
        pred=classify(title)[1]=='S3'
        counts[('t' if label==pred else 'f')+('p' if pred else 'n')]+=1
    return counts


class Offline(unittest.TestCase):
    def setUp(self):
        self.db=sqlite3.connect(':memory:')
        self.addCleanup(self.db.close)
        self.lab=Desk(self.db)

    def poll(self,s,t,items,**kw):
        return self.lab.ingest(dict(source=s,received=t,body=encode(items))|kw)

    def test_source_failure(self):
        self.assertEqual(self.poll('Venue',0,[],body='<html>broken</html>'),'FAILED')
        self.assertEqual(self.poll('Venue',1,[],redirect='https://invalid.test/'),'FAILED')
        self.assertEqual(self.poll('Venue',2,[],elapsed_ms=10001),'FAILED')
        self.assertEqual(self.poll('Venue',3,[],status=304),'FAILED')
        self.assertEqual(self.poll('Venue',4,[]),'OK_NOCHANGE')
        self.assertEqual(self.poll('Venue',5,[],status=503),'FAILED')
        self.assertEqual(self.lab.snapshot(6)['feeds'][0]['last_ok'],4)
        self.assertEqual(self.poll('Venue',7,[notice(title='Run tools <script>alert()</script>')]),'OK_NEW')
        self.assertEqual(self.lab.snapshot(7)['events'][0]['status'],'Unclassified')

    def test_syndication_and_revisions(self):
        for i in range(5):
            self.poll('Wire',i,[notice('Wire',origin='Venue')])
        self.assertEqual(self.lab.snapshot(5)['events'][0]['status'],'Unconfirmed')
        self.poll('Venue',6,[notice()])
        [event]=self.lab.snapshot(6)['events']
        self.assertEqual(event['url'],'fixture://venue/a')
        self.assertEqual(len(event['evidence']),6)
        self.poll('Venue',7,[notice(action='resolve')])
        self.assertEqual(self.lab.snapshot(7)['events'][0]['status'],'Resolved')
        self.assertEqual(self.lab.snapshot(6)['veto'][PAIRS[0]]['state'],'BLOCK')

    def test_windows(self):
        self.poll('Venue',0,[notice(title='Maintenance overnight',start=M,end=2*M)])
        self.poll('Regulator',0,[])
        state=lambda t:self.lab.snapshot(t)['veto'][PAIRS[0]]['state']
        self.assertEqual(state(0),'CLEAR')
        self.assertEqual(state(M),'BLOCK')
        self.assertEqual(state(31*M),'BLOCK')
        self.assertEqual(state(32*M),'UNKNOWN')
        self.assertEqual(state(40*M),'UNKNOWN')

    def test_held_out(self):
        c=metrics()
        self.assertEqual(sum(c.values()),72)
        self.assertGreaterEqual(c['tp']/(c['tp']+c['fn']),.95)
        self.assertEqual(c['fp'],0)

    def test_market_cutoff(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/'market.db'
            db=sqlite3.connect(path)
            db.execute('CREATE TABLE quotes(id,pair,received,body)')
            for t in (NOW,NOW+H):
                db.execute('INSERT INTO quotes VALUES(?,?,?,?)',(t,PAIRS[0],t,encode(dict(event=t,received=t,
                           mid=100,spread=2,asks=[[101,3]],bids=[[99,2]]))))
            db.commit()
            db.close()
            [quote]=observed_rows(path,NOW)
            self.assertEqual(quote['depth'],198)
            row=dict(pair=PAIRS[0],id='x',first=NOW,kind='Upgrade',confirmed=True)
            [result]=study([row],[quote,quote|dict(received=NOW+H)],NOW)
            self.assertEqual(result['status'],'Pending')
            self.assertEqual(result['missing'],48)

    def test_replay(self):
        with TemporaryDirectory() as tmp:
            base=Path(tmp)/'news'
            result=demo(base)
            self.assertEqual(load(base),result)
            self.assertEqual(result,demo())
            self.assertEqual(result['silent'][PAIRS[0]]['state'],'UNKNOWN')
            study_row=next(s for s in result['studies'] if s['kind']=='Maintenance')
            self.assertEqual(len(study_row['controls']),20)
            self.assertEqual(len(study_row['samples']),49)
            (base/'raw.json').chmod(0o600)
            (base/'raw.json').write_text('{}')
            with self.assertRaises(ValueError):
                load(base)

    def test_cadence(self):
        rows=[dict(received=NOW-(43202-i)*M,spread=1,depth=100,mid=50) for i in range(43203)]
        self.assertFalse(due('Venue',NOW-6*M,NOW,rows))
        rows[-1]['depth']=20
        self.assertTrue(due('Venue',NOW-6*M,NOW,rows))
        self.assertFalse(due('Venue',NOW-4*M,NOW,rows))
        self.assertFalse(due('Wire',NOW-6*M,NOW,rows))
