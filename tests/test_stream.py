"""Stream tests use local synthetic fixtures, no browser, server or network."""
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import json
import sqlite3

from campaign.offline_market import START, run
from dashboard import stream
from dashboard.__main__ import handler
from desk.market import PAIRS


class Stream(TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.path=self.root/'observed.db'

    def test_archive_projection(self):
        folder=self.root/'archive'
        data=run(folder,minutes=2,start=START+86400000,history_days=2)
        result=stream.rebuild(folder,self.path)
        self.assertEqual(result,stream.rebuild(folder,self.root/'clone'))
        s=stream.snapshot(self.path,data['start']+60000)
        self.assertLess(s['attempts'],data['attempts'])
        self.assertEqual(stream.snapshot(self.path,data['start']+300000)['attempts'],data['attempts'])
        for p,d in s['markets'].items():
            self.assertEqual(d['coverage'][-1],2)
            self.assertTrue(any(b['backfill'] for b in d['hourly']))
            self.assertTrue(d['daily'])
        with self.assertRaises(FileExistsError):
            stream.rebuild(folder,self.path)

    def test_deadlines_and_no_retroactive_books(self):
        stream.seed(self.path,START)
        for dt,state in ((-1,'offline'),(0,'fresh'),(90000,'fresh'),(90001,'stale'),
                         (300000,'stale'),(300001,'offline')):
            report=stream.snapshot(self.path,START+dt)
            self.assertEqual(report['state'],state)
            for p,d in report['markets'].items():
                self.assertEqual('mid' in d,state in ('fresh','stale'))
                self.assertEqual('costs' in d,state=='fresh')
                self.assertEqual(d['coverage'][-1],int(dt>=0))
                self.assertEqual(len(d['history']),60)
        with self.assertRaises(sqlite3.Error):
            stream.snapshot(self.root/'missing',START)
        self.assertFalse((self.root/'missing').exists())

    def test_commit_callback_rollback_replay_and_invalid(self):
        saved=[]
        def fail(rows):
            saved.extend(rows)
            raise OSError('test')
        with stream.Store(self.path,stream.demo_policy()) as store:
            before=store.digest()
            with self.assertRaises(OSError):
                stream.tick(store,START,fail)
            self.assertEqual(store.digest(),before)
            with store.db:
                for row in saved:
                    store._ingest(row)
            once=store.digest()
            store.ingest(saved[-1])
            self.assertEqual(store.digest(),once)
            for mutation in (dict(attempt=33),dict(raw='different'),dict(source='observed')):
                with self.assertRaises(ValueError):
                    store.ingest(saved[-1]|mutation)
            store.ingest(saved[-1]|dict(attempt=len(saved)+1,quality='DEGRADED',reason='clock drift',success=False))
            d=stream.snapshot(self.path,START)['markets'][PAIRS[-1]]
            self.assertEqual(d['state'],'invalid')
            self.assertEqual(d['quality'],'degraded')
            self.assertNotIn('mid',d)

    def test_read_only_routes(self):
        args=SimpleNamespace(home=self.root,port=8765,observed=self.path)
        service=handler(args,'token',b'home')
        def call(route,method='GET',token='token',host='localhost:8765'):
            request=f'{method} {route} HTTP/1.0\r\nHost: {host}\r\nX-Desk-Token: {token}\r\n\r\n'
            data=BytesIO()
            conn=SimpleNamespace(makefile=lambda *args:BytesIO(request.encode()),sendall=data.write)
            service(conn,('127.0.0.1',1),None)
            head,_,body=data.getvalue().partition(b'\r\n\r\n')
            return int(head.split()[1]),body
        self.assertEqual(call('/observed')[0],503)
        self.assertEqual(call('/observed',method='POST')[0],501)
        self.assertEqual(call('/observed',host='outside')[0],403)
        self.assertEqual(call('/observed',token='wrong')[0],403)
        self.assertEqual(call('/orders')[0],404)
        self.assertEqual(call('/status',token='wrong')[0],403)
        stream.seed(self.path,START)
        with patch('dashboard.__main__.time.time_ns',return_value=START*1000000):
            status,body=call('/observed')
        self.assertEqual(status,200)
        self.assertEqual(json.loads(body)['state'],'fresh')
        request=b'GET / HTTP/1.0\r\nHost: localhost:8765\r\n\r\n'
        for error in (BrokenPipeError,ConnectionResetError):
            def disconnect(data):
                raise error()
            conn=SimpleNamespace(makefile=lambda *args:BytesIO(request),sendall=disconnect)
            disconnected=service(conn,('127.0.0.1',1),None)
            self.assertTrue(disconnected.close_connection)
        self.assertEqual(call('/')[0],200)
