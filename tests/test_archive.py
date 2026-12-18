from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from campaign.archive import Journal, verify, seal
from desk.fixtures import digest,encode

class Archive(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)/'raw'
        self.root.mkdir()
        self.anchor=self.root.parent/'operator.json'
        from tests.test_clock import POLICY
        self.policy=digest(encode(POLICY))
        with Journal(self.root) as log:
            for t in (3599999,3600000):
                i=log.begin(t,'book','BTC/INR')
                log.finish(i,dict(kind='book',pair='BTC/INR',received=t,success=False,
                           error_type='TimeoutError',policy=self.policy))
        seal(self.root,self.anchor)
        self.paths=sorted(self.root.glob('*/*.json'))

    def test_rotation_and_failure(self):
        self.assertEqual(verify(self.root,self.anchor)['failed'],2)
        self.assertEqual(len(self.paths),2)

    def test_removed_tail(self):
        self.paths[-1].unlink()
        with self.assertRaises(ValueError):
            verify(self.root,self.anchor)

    def test_substitution(self):
        self.paths[0].unlink()
        self.paths[0].write_text(self.paths[1].read_text())
        with self.assertRaises(ValueError):
            verify(self.root,self.anchor)

    def test_crash(self):
        with Journal(self.root) as log:
            log.begin(3601000,'hour','BTC/INR')
        with self.assertRaises(ValueError):
            verify(self.root,self.anchor)
        with self.assertRaises(ValueError):
            seal(self.root,self.anchor.with_name('replacement'))

    def test_independent_anchor(self):
        with Journal(self.root) as log:
            i=log.begin(3601000,'hour','BTC/INR')
            log.finish(i,dict(kind='hour',pair='BTC/INR',received=3601000,success=False,
                       error_type='OSError',policy=self.policy))
        with self.assertRaises(ValueError):
            verify(self.root,self.anchor)

    def test_observed_round_trip(self):
        from tests.test_clock import POLICY, ROW, BOOK
        from campaign.capture import records
        raw=encode(BOOK)
        with Journal(self.root) as log:
            i=log.begin(3601000,'book','BTC/INR')
            record=ROW|dict(kind='book',pair='BTC/INR',success=True,
                            raw=raw,sha256=digest(raw),policy=self.policy)
            for k in ('sent','received','checked'):
                record[k]+=3500000
            record['tracking']=record['tracking'].replace(',100,',',3600,')
            record['raw']=encode(BOOK|dict(timestamp=3601050))
            record['sha256']=digest(record['raw'])
            log.finish(i,record)
        anchor=seal(self.root,self.anchor.with_name('closed'))
        with self.assertRaisesRegex(ValueError,'policy drift'):
            list(records(self.root,{},anchor))
        [(p,b)]=records(self.root,POLICY,anchor)
        self.assertEqual((p,b['uncertainty']),('BTC/INR',6))

    def test_null_commitment(self):
        invalid=self.root.parent/'invalid.json'
        invalid.write_text('null')
        with self.assertRaises(ValueError):
            verify(self.root,invalid)
