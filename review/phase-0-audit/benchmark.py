"""Offline F8 sample. Run with python3 review/phase-0-audit/benchmark.py."""
import json
import math
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter


def reopen(path):
    from campaign.forward import Run
    start=perf_counter()
    service=Run(path)
    print(json.dumps(dict(seconds=perf_counter()-start,rows=service.index,head=service.head)))
    service.close()


def verify(path,count,head):
    # Request a cold read of these two files only. Cache eviction is advisory.
    for file in path.iterdir():
        with file.open('rb') as f:
            os.posix_fadvise(f.fileno(),0,0,os.POSIX_FADV_DONTNEED)
    start=perf_counter()
    data=json.loads(subprocess.check_output([sys.executable,__file__,'reopen',str(path)]))
    total=perf_counter()-start
    if data['rows']!=count or data['head']!=head:
        raise ValueError('replay mismatch')
    return dict(replay_s=data['seconds'],process_s=total)


def checkpoint(path,count,head,times):
    backup=path.parent/f'backup-{count}'
    restore=path.parent/f'restore-{count}'
    start=perf_counter()
    shutil.copytree(path,backup)
    backup_s=perf_counter()-start
    restart=verify(path,count,head)
    start=perf_counter()
    shutil.copytree(backup,restore)
    copy_s=perf_counter()-start
    restored=verify(restore,count,head)
    latency=sorted(times)
    print(json.dumps(dict(rows=count,sqlite_bytes=(path/'events.sqlite').stat().st_size,
        append_ms={p:1000*latency[math.ceil(p*len(times)/100)-1] for p in (50,95,99,100)} if times else None,
        backup_s=backup_s,restart=restart,restore_copy_s=copy_s,restore=restored)),flush=True)


def run():
    from campaign.forward import Run,freeze
    from campaign.rules import manifest
    from campaign.example import START,bands
    from campaign.protocol import fingerprint
    from desk.engine import DAY
    from desk.fixtures import book,rules
    from desk.market import PAIRS,D
    path=Path('run')
    history={p:[dict(event=START-i*DAY,open=D(100),low=D(99),high=D(101),
                    close=D(100),volume=D(1)) for i in reversed(range(220))] for p in PAIRS}
    freeze(path,manifest()[0],START,365,33,D(0),D(0),history,bands()['base'])
    service=Run(path)
    print(sys.version,sqlite3.sqlite_version,fingerprint(),
          service.db.execute('PRAGMA journal_mode').fetchone(),
          service.db.execute('PRAGMA synchronous').fetchone(),flush=True)
    times=[]
    for sec in range(50000):
        t=START+sec*1000
        inputs=[]
        for p in PAIRS:
            if sec%900==0:
                inputs.extend([rules(pair=p,effective=t,received=t),
                               dict(kind='status',pair=p,active=True,received=t)])
            if sec%60==0:
                inputs.append(book(pair=p,event=t,received=t,id=sec))
        start=perf_counter()
        service.append(dict(now=t,inputs=inputs))
        times.append(perf_counter()-start)
        if service.index in (120,10000,50000):
            if service.index>120:
                disk=sqlite3.connect(path/'events.sqlite')
                service.db.backup(disk)
                disk.close()
                times=[]
            service.close()
            checkpoint(path,service.index,service.head,times)
            if sec<49999:
                service=Run(path)
                # Generate larger replay logs in memory. Do not time these writes.
                memory=sqlite3.connect(':memory:')
                service.db.backup(memory)
                service.db.close()
                service.db=memory


if __name__=='__main__':
    if len(sys.argv)==1:
        root=Path(__file__).resolve().parents[2]
        with TemporaryDirectory() as temp:
            for package in ('desk','campaign'):
                folder=Path(temp)/package
                folder.mkdir()
                for src in (root/package).iterdir():
                    if src.suffix in ('.py','.c'):
                        shutil.copyfile(src,folder/src.name)
            shutil.copyfile(__file__,Path(temp)/'benchmark.py')
            subprocess.run([sys.executable,'benchmark.py','run'],cwd=temp,check=True)
    elif sys.argv[1]=='reopen':
        reopen(Path(sys.argv[2]))
    elif sys.argv[1]=='run':
        run()
