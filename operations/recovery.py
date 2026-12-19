"""Kill only a disposable synthetic worker, then verify its automatic restart."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic,sleep

from dashboard.stream import Store,demo_policy,snapshot
from .health import status
from .runtime import Journal,supervise,utc


def run(root):
    children=[]
    killed=None
    original=None
    report={}
    def launch():
        if len(children)>=2:
            raise RuntimeError('unexpected restart')
        p=subprocess.Popen([sys.executable,'-B','-m','operations.runtime','worker',str(root)])
        children.append(p)
        return p
    start=monotonic()
    class Finished(Exception):
        pass
    def observe(delay):
        nonlocal killed,original
        sleep(delay)
        now=utc()
        if monotonic()-start>150:
            raise TimeoutError('recovery timed out')
        beat=status(root,now)['last_beat_ms']
        if beat is None:
            return
        if killed is None and len(children)==1:
            original=snapshot(root/'observed.db',now)
            if original['state']!='fresh':
                raise RuntimeError('first batch unavailable')
            children[0].kill()
            killed=(monotonic(),beat)
        elif killed and len(children)==2 and beat>killed[1]:
            elapsed=monotonic()-killed[0]
            current=snapshot(root/'observed.db',now)
            if elapsed>120 or current['state']!='fresh' or current['attempts']<original['attempts']:
                raise RuntimeError('recovery target missed')
            report.update(seconds=round(elapsed,3),prior=original['attempts'],
                          after=current['attempts'],restarts=status(root,now)['restarts'])
            raise Finished
    try:
        supervise(root,launch=launch,sleep=observe)
    except Finished:
        pass
    finally:
        for p in children:
            if p.poll() is None:
                p.kill()
            p.wait()
    if report.get('restarts')!=1:
        raise RuntimeError('unexpected recovery count')
    with Store(root/'observed.db',demo_policy()) as store:
        chain=Journal(root,store)
        if chain.index!=report['after']:
            raise RuntimeError('raw and database counts differ')
        total,unique=store.db.execute('SELECT count(*),count(DISTINCT pair || slot) FROM quotes WHERE baseline').fetchone()
        if total!=unique:
            raise RuntimeError('duplicate baseline slots')
    return report|dict(source='synthetic',raw_verified=True,duplicate_slots=0)


if __name__=='__main__':
    with TemporaryDirectory() as tmp:
        print(json.dumps(run(Path(tmp)),indent=2))
