"""Offline streaming rehearsal and bounded restart supervisor. Never starts the dashboard."""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

from dashboard.stream import Store,demo_policy,tick,snapshot
from desk.fixtures import encode,digest
from .backup import sync
from .health import Health


def utc():
    return time.time_ns()//1000000


@contextmanager
def exclusive(root,name='writer',blocking=False):
    root.mkdir(parents=True,mode=0o700,exist_ok=True)
    with (root/(name+'.lock')).open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|(0 if blocking else fcntl.LOCK_NB))
        yield


class Journal:
    """Write one sealed batch before the matching SQLite transaction commits."""
    def __init__(self,folder,store):
        self.path=folder/'raw'
        self.path.mkdir(mode=0o700,exist_ok=True)
        self.head='0'*64
        self.last=-1
        self.index=0
        with store.db:
            for path in sorted(self.path.glob('*.json')):
                body=path.read_text()
                data=json.loads(body)
                if path.is_symlink() or data['previous']!=self.head or path.name!=self.name(body):
                    raise ValueError('broken stream chain')
                for row in data['rows']:
                    if row['attempt']!=self.index+1:
                        raise ValueError('missing attempt')
                    store._ingest(row)
                    self.index+=1
                    self.last=row['received']
                self.head=digest(body)
            if store.db.execute('SELECT count(*) FROM attempts').fetchone()[0]!=self.index:
                raise ValueError('missing stream batch')

    def name(self,body):
        return f'{self.index+1:014d}-{digest(body)}.json'

    def append(self,rows):
        body=encode(dict(previous=self.head,rows=rows))
        with tempfile.NamedTemporaryFile(dir=self.path,mode='w') as tmp:
            tmp.write(body)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.link(tmp.name,self.path/self.name(body))
            sync(self.path)
        self.head=digest(body)
        self.index+=len(rows)
        self.last=rows[-1]['received']


def cycle(store,journal,root,now,health,*,free=None):
    if free is None:
        usage=shutil.disk_usage(root)
        free=100*usage.free/usage.total
    if not health.disk(free,now):
        return False
    if now<journal.last:
        health.alarm('clock','critical',now)
        return False
    # Initial reading may be outside the window. Never credit a late minute.
    if journal.last<0 or (now//60000!=journal.last//60000 and now%60000>=52000):
        tick(store,now,before_commit=journal.append)
    health.inspect(snapshot(root/'observed.db',now),now)
    health.beat(now)
    return True


def worker(root,once=False):
    with exclusive(root),Health(root) as health:
        try:
            with Store(root/'observed.db',demo_policy()) as store:
                with exclusive(root,'checkpoint',blocking=True):
                    journal=Journal(root,store)
                health.alarm('archive',None,utc())
                prev=None
                while True:
                    now=utc()
                    mono=time.monotonic_ns()//1000000
                    if prev and abs(now-prev[0]-mono+prev[1])>250:
                        health.alarm('clock','critical',now)
                        raise RuntimeError('clock discontinuity')
                    prev=now,mono
                    with exclusive(root,'checkpoint',blocking=True):
                        ok=cycle(store,journal,root,utc(),health)
                    if not ok:
                        if once:
                            raise RuntimeError('disk or clock guard')
                    if once:
                        return
                    time.sleep(5)
        except ValueError:
            health.alarm('archive','critical',utc())
            raise


def supervise(root,*,timeout=35,restart_limit=5,launch=None,sleep=time.sleep,clock=time.monotonic):
    """Observe the child's persisted progress, including when the child hangs."""
    from .health import status
    with exclusive(root,'supervisor'),Health(root) as health:
        failures=0
        while True:
            last=status(root,utc())['last_beat_ms']
            started=progress=clock()
            child=(launch() if launch else subprocess.Popen(
                [sys.executable,'-B','-m','operations.runtime','worker',str(root)],
                stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
            hung=False
            try:
                while child.poll() is None:
                    beat=status(root,utc())['last_beat_ms']
                    if beat is not None and beat!=last:
                        last,progress=beat,clock()
                    if clock()-progress>timeout:
                        hung=True
                        break
                    sleep(1)
                if not hung and child.returncode==0:
                    return
            finally:
                if child.poll() is None:
                    child.kill()
                child.wait()
            failures=1 if clock()-started>300 else failures+1
            health.restart(utc(),hung)
            if failures>restart_limit:
                raise RuntimeError('recovery budget exhausted')
            sleep(min(30,2**failures))


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['once','worker','supervise'])
    parser.add_argument('root',type=Path)
    args=parser.parse_args()
    if args.action=='supervise':
        supervise(args.root)
    else:
        worker(args.root,args.action=='once')
