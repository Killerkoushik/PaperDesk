from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from campaign.intelligence import Registry, refresh, clear
from desk.fixtures import digest, encode
from desk.market import PAIRS

class Veto(unittest.TestCase):
    def setUp(self):
        self.reg=Registry(':memory:')
        self.addCleanup(self.reg.db.close)
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.notice=dict(origin='venue',pair=PAIRS[0],claim='suspension',incident_id='a',direction=-1,url='fixture')

    def poll(self,t,notices):
        (self.root/(digest('venue')+'.json')).write_text(encode(dict(received=t,success=True,notices=notices)))
        return refresh(self.reg,self.root,dict(venue=True),t)

    def test_expiry_is_not_renewed_by_reading(self):
        self.poll(0,[])
        row=refresh(self.reg,self.root,dict(venue=True),1800000)
        self.assertTrue(clear(row,PAIRS[0],1800000))
        self.assertFalse(clear(row,PAIRS[0],1800001))
        self.assertFalse(clear(refresh(self.reg,self.root,dict(venue=True),2400000),PAIRS[0],2400000))
        self.assertTrue(clear(self.poll(2400001,[]),PAIRS[0],2400001))

    def test_suspension_until_explicit_resolution(self):
        row=self.poll(0,[self.notice])
        self.assertTrue(row['unresolved'])
        self.assertFalse(clear(row,PAIRS[0],0))
        self.assertTrue(clear(row,PAIRS[1],0))
        self.assertFalse(clear(self.poll(90000000,[]),PAIRS[0],90000000))
        row=self.poll(90000001,[self.notice|dict(resolved=True)])
        self.assertTrue(clear(row,PAIRS[0],90000001))

    def test_nonofficial_clear_ignored(self):
        self.poll(0,[self.notice])
        self.reg.register('wire',False,False)
        self.reg.poll('wire',1,True,[self.notice|dict(resolved=True)])
        self.assertFalse(clear(self.poll(2,[]),PAIRS[0],2))

    def test_missing_and_expired_poll_replay(self):
        from campaign.forward import Run,freeze
        from campaign.example import START,history,bands
        from campaign.rules import manifest
        from desk.market import D
        path=self.root/'trial'
        warm={p:rows[369:589] for p,rows in history().items()}
        freeze(path,manifest()[0],START,365,33,D(0),D(0),warm,bands()['base'])
        run=Run(path)
        try:
            for t in (START,START+1,START+1800002):
                row=(self.poll(t,[]) if t==START+1 else
                     refresh(self.reg,self.root,dict(venue=True),t))
                run.append(dict(now=t,inputs=[row]))
                self.assertEqual(clear(run.news,PAIRS[0],t),t==START+1)
        finally:
            run.close()
        replay=Run(path)
        self.addCleanup(replay.close)
        self.assertEqual(run.head,replay.head)

    def test_malformed_and_distinct_incidents(self):
        self.assertFalse(clear(self.poll(0,None),PAIRS[0],0))
        self.poll(1,[self.notice,self.notice|dict(incident_id='b')])
        self.assertFalse(clear(self.poll(2,[self.notice|dict(resolved=True)]),PAIRS[0],2))
