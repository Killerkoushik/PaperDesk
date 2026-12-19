from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from operations import health,notify,runtime,backup
from dashboard.stream import snapshot,Store,demo_policy,tick
from dashboard.observed import START

class Operations(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.data=self.root/'data'
        self.h=health.Health(self.data)
        self.addCleanup(self.h.db.close)

    def test_notification_retry_and_expiry(self):
        self.h.beat(START)
        self.h.disk(18,START)
        self.h.disk(18,START+1)
        self.assertEqual(health.status(self.data,START)['pending'],1)
        def fail(*args):
            raise TimeoutError()
        self.assertEqual(self.h.deliver(fail,START),0)
        receiver=notify.local(self.root/'receiver')
        self.assertEqual(self.h.deliver(receiver,START+1000),0)
        self.assertEqual(self.h.deliver(receiver,START+61000),1)
        self.assertFalse(list((self.root/'receiver').glob('*heartbeat*')))
        self.h.monitor(START+91000)
        self.assertEqual(health.status(self.data,START+91000)['state'],'offline')
        self.h.disk(80,START+92000)
        self.h.beat(START+92000)
        self.assertEqual(self.h.deliver(receiver,START+92000),4)
        self.assertEqual(health.status(self.data,START+92000)['state'],'healthy')
        packets=[json.loads(p.read_text()) for p in (self.root/'receiver').glob('*')]
        self.assertIn(dict(ok=True,counter=2),packets)
        self.assertTrue(all(set(p) in ({'ok','counter'},{'at_ms','code','level','state'}) for p in packets))

    def test_gateway_isolated(self):
        cfg=dict(alert='https://alerts.invalid/notify',heartbeat='https://watch.invalid/check')
        for url in ('http://alerts.invalid/','https://a:pass@alerts.invalid/','https://alerts.invalid/?token=x'):
            with self.assertRaises(ValueError):
                notify.gateway(cfg|dict(alert=url))
        with patch('operations.notify.http.client.HTTPSConnection') as conn:
            send=notify.gateway(cfg)
            with self.assertRaises(ValueError):
                send('alert',dict(price=100),1)
            conn.assert_not_called()
            conn.return_value.getresponse.return_value.status=302
            self.assertFalse(send('heartbeat',dict(ok=True,counter=1),1))
            conn.return_value.getresponse.return_value.status=204
            self.assertTrue(send('heartbeat',dict(ok=True,counter=1),1))
            self.assertEqual(conn.call_count,2)

    def test_durable_batch_before_commit(self):
        db=self.data/'observed.db'
        with Store(db,demo_policy()) as s:
            j=runtime.Journal(self.data,s)
            self.assertFalse(runtime.cycle(s,j,self.data,START,self.h,free=5))
            self.assertEqual(j.index,0)
            def crash(rows):
                j.append(rows)
                raise RuntimeError('crash after writing raw')
            with self.assertRaises(RuntimeError):
                tick(s,START,crash)
            self.assertEqual(s.db.execute('SELECT count(*) FROM attempts').fetchone()[0],0)
        with Store(db,demo_policy()) as s:
            j=runtime.Journal(self.data,s)
            n=j.index
            self.assertGreater(n,0)
            runtime.cycle(s,j,self.data,START,self.h,free=75)
            self.assertEqual(n,j.index)
            self.assertEqual(snapshot(db,START)['state'],'fresh')
            self.assertEqual(snapshot(db,START+91000)['state'],'stale')
            self.assertEqual(snapshot(db,START+301000)['state'],'offline')
            self.assertFalse(runtime.cycle(s,j,self.data,START-1,self.h,free=75))
            path=next((self.data/'raw').glob('*.json'))
            path.write_text(path.read_text()+' ')
            with self.assertRaises(ValueError):
                runtime.Journal(self.data,s)

    def test_supervisor_recovers_kill_and_hang(self):
        children=[]
        def launch():
            commands=['import os,signal; os.kill(os.getpid(),signal.SIGKILL)',
                      'import time; time.sleep(30)','pass']
            child=subprocess.Popen([sys.executable,'-c',commands[len(children)]])
            children.append(child)
            return child
        runtime.supervise(self.data,launch=launch,timeout=.5,sleep=lambda t:runtime.time.sleep(.02))
        self.assertEqual([p.returncode for p in children],[-9,-9,0])
        self.assertEqual(health.status(self.data,START)['restarts'],2)

    def test_disk_and_restore(self):
        with self.assertRaises(ValueError):
            backup.backup(self.data,self.root/'same-disk')
        self.h.beat(START)
        target=self.root/'copy'
        seal=backup.backup(self.data,target,rehearsal=True)
        self.assertEqual(backup.restore(target,self.root/'restored',seal),1)
        self.assertEqual(health.status(self.root/'restored',START)['last_beat_ms'],START)
        with self.assertRaises(ValueError):
            backup.restore(target,self.root/'bad','000')
        with self.assertRaises(FileExistsError):
            backup.restore(target,self.root/'restored',seal)
        (target/'unexpected').touch()
        with self.assertRaises(ValueError):
            backup.restore(target,self.root/'extra',seal)

    def test_weekly_encrypted(self):
        from cryptography.fernet import Fernet,InvalidToken
        key=self.root/'key'
        key.write_bytes(Fernet.generate_key())
        key.chmod(0o600)
        drive=self.root/'drive'
        drive.mkdir()
        (self.data/'note').write_text('private test content')
        seal=backup.backup(self.data,drive/'copy',key=key,rehearsal=True)
        for path in (drive/'copy').iterdir():
            self.assertNotIn(b'private test content',path.read_bytes())
        backup.restore(drive/'copy',self.root/'restored',seal,key=key)
        self.assertEqual((self.root/'restored/note').read_text(),'private test content')
        key.write_bytes(Fernet.generate_key())
        with self.assertRaises(InvalidToken):
            backup.restore(drive/'copy',self.root/'wrong',seal,key=key)

    def test_independent_mount_and_drill(self):
        from operations.maintenance import maintain
        from cryptography.fernet import Fernet
        drive=self.root/'volume'
        drive.mkdir()
        key=self.root/'secret'
        key.write_bytes(Fernet.generate_key())
        key.chmod(0o600)
        with self.assertRaises(ValueError):
            maintain(self.data,drive,'weekly',key,now=START)
        result=maintain(self.data,drive,'weekly',key,rehearsal=True,now=START)
        self.assertEqual(maintain(self.data,drive,'drill',key,rehearsal=True),result)
        self.assertEqual(health.status(self.data,START)['last_backup_ms'],START)

    def test_host_clock_probe(self):
        from operations.clockcheck import probe
        with patch('operations.clockcheck.tracking',side_effect=ValueError('missing')):
            self.assertEqual(probe()['state'],'unverified')
        with patch('operations.clockcheck.stamp',side_effect=[(101000,10),(101010,20)]), \
             patch('operations.clockcheck.tracking',return_value='C0000201,192.0.2.1,3,100,0.001,0,0,0,0,0,0.006,0.002,1,Normal'):
            self.assertEqual(probe()['uncertainty_ms'],6)
