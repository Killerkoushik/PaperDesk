import gzip
import hashlib
import json
import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from dashboard import observed as lab
from dashboard.__main__ import fixture_bytes,FIXTURES
from desk.market import PAIRS


class Rehearsal(unittest.TestCase):
    def test_archive_rebuild(self):
        saved=json.loads(fixture_bytes())
        self.assertEqual((saved['source'],saved['mode'],saved['eligible']),('synthetic','fixture',False))
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'replay'
            lab.build(root,FIXTURES.parent/'raw.jsonl.gz',saved['raw_hash'])
            self.assertEqual((root/'fixtures.json').read_bytes(),fixture_bytes())
            with sqlite3.connect(root/'observed.db') as db:
                self.assertEqual(db.execute('SELECT count(*) FROM samples').fetchone()[0],129636)
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_cutoffs(self):
        data=json.loads(fixture_bytes())
        for i,p in enumerate(PAIRS):
            self.assertEqual(len(data['coverage'][p]),30)
            self.assertEqual(min(data['coverage'][p]),1368-i)
            def book(name):
                return data['scenes'][name]['markets'][p]
            self.assertEqual(book('Healthy')['state'],'fresh')
            self.assertEqual(book('Stale')['state'],'stale')
            self.assertNotIn('costs',book('Stale'))
            self.assertEqual(book('Outage')['state'],'offline')
            for name in ('Outage','Crossed book','Clock drift','Late quote'):
                self.assertNotIn('mid',book(name))
                self.assertNotIn('bids',book(name))
                self.assertNotIn('costs',book(name))
            self.assertEqual(book('Crossed book')['reason'],'crossed')
            self.assertIn('uncertainty',book('Clock drift')['reason'])
            self.assertEqual(book('Late quote')['reason'],'clock or stale book')
            self.assertTrue(all(v is None for v in book('Shallow depth')['costs'].values()))
            self.assertGreater(book('Recovered')['costs']['800'],0)
            self.assertEqual(len(book('Recovered')['history']),60)

    def test_refuse_tamper_or_incomplete_input(self):
        with TemporaryDirectory() as tmp:
            bad=Path(tmp)/'corrupt.gz'
            bad.write_bytes(gzip.compress(b''))
            for sha in ('broken',hashlib.sha256(bad.read_bytes()).hexdigest()):
                with sqlite3.connect(':memory:') as db, self.assertRaises(ValueError):
                    lab.ingest(db,bad,sha)
            with patch('dashboard.__main__.FIXTURES',bad), self.assertRaises(ValueError):
                fixture_bytes()

    def test_visibility_boundaries(self):
        from desk.fixtures import book, rules
        for age,state in ((90000,'fresh'),(90001,'stale'),(300000,'stale'),(300001,'offline')):
            frame=lab.frame(0,'timeout',book(received=lab.START-age),rules())
            self.assertEqual(frame['state'],state)
            self.assertNotIn('costs',frame)
