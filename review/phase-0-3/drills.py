"""Offline Phase 0.3 probes. Run from repository root with PYTHONPATH=."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import errno
import json
import shutil
import socket
import subprocess
import sys
from campaign import capture,archive
from campaign.feasibility import calculate
from dashboard.observed import START,MINUTE,PAIRS,POLICY
from desk.fixtures import encode

codes={'I-'+p.replace('/','_'):p for p in PAIRS}
metadata=[dict(pair=c,symbol=p.replace('/',''),step='0.00000001',target_currency_precision=8,
               min_notional='10',min_quantity='0.00000001',status='active') for c,p in codes.items()]
tariff=dict(tick='1',effective=START-86400000,tier='fixture',currency='INR',fee='0.0059',fee_step='0.00000001')
policy=POLICY|dict(rights='fixture',local_retention='fixture',capture_verified='fixture',
                   fees_verified='fixture',rules_verified='fixture',valid_from=START-MINUTE,
                   expires=START+16*MINUTE,max_requests_minute=60,book_lead_ms=8000,
                   book_interval_ms=MINUTE,tariff={p:tariff for p in PAIRS})
now=START-30000

class Done(Exception):
    pass

def advance(seconds):
    global now
    now+=int(seconds*1000)
    if now>=START+11*MINUTE:
        raise Done

def response(kind,code,policy):
    advance(.1)
    if kind!='book':
        return 'fixture',encode(metadata if kind=='metadata' else [])
    slot=(now-START+MINUTE-1)//MINUTE
    if 1<=slot<=10:
        raise (socket.gaierror('DNS failure'),TimeoutError('timeout'),OSError('HTTP 429'),OSError('HTTP 503'))[slot%4]
    return 'fixture',encode(dict(timestamp=now-100,bids={'100':'20'},asks={'101':'20'}))

def interruption(root):
    process=subprocess.Popen([sys.executable,'-B','-c',"""
from campaign.archive import Journal
from pathlib import Path
import time,sys
with Journal(Path(sys.argv[1])) as log:
    print(log.begin(0,'book','BTC/INR'),flush=True)
    time.sleep(60)
""",str(root)],stdout=subprocess.PIPE,text=True)
    try:
        assert process.stdout.readline().strip()=='1'
    finally:
        process.kill()
        process.wait()
    process.stdout.close()

def refuse(root):
    try:
        archive.seal(root,root.parent/'unexpected.json')
    except ValueError as exc:
        assert 'incomplete' in str(exc)
        return
    raise AssertionError('incomplete archive sealed')

with TemporaryDirectory() as tmp:
    base=Path(tmp)
    raw=base/'raw'
    anchor=base/'anchor.json'
    with patch.object(capture,'fetch',response),patch.object(capture,'stamp',lambda:(now,now)), \
         patch.object(capture.time,'time_ns',lambda:now*1000000),patch.object(capture.time,'sleep',advance), \
         patch.object(capture,'tracking',lambda:f'C0000201,192.0.2.1,3,{now//1000-1},0.004,0,0,0,0,0,0.006,0.002,1,Normal'), \
         patch.object(capture,'HTTPSConnection',side_effect=AssertionError('network disabled')):
        try:
            capture.capture(raw,policy)
        except Done:
            pass
    seal=archive.seal(raw,anchor)
    assert seal['attempts']==43 and seal['failed']==30,seal
    backup=base/'restored'
    shutil.copytree(raw,backup)
    assert archive.verify(backup,anchor)==seal
    samples=list(capture.measured(backup,policy,START,seal))
    result=calculate(samples,START,{})
    for pair in PAIRS:
        assert [b['now'] for b,r in samples if b['pair']==pair]==[START,START+11*MINUTE]
        assert result['coverage'][pair][0]==2
    for case in ('kill','disk'):
        root=base/case
        root.mkdir()
        if case=='kill':
            interruption(root)
        else:
            with archive.Journal(root) as log:
                i=log.begin(0,'book',PAIRS[0])
                with patch.object(archive,'immutable',side_effect=OSError(errno.ENOSPC,'fixture')):
                    try:
                        log.finish(i,dict(received=1,kind='book',pair=PAIRS[0]))
                    except OSError as exc:
                        assert exc.errno==errno.ENOSPC
        refuse(root)
    print(json.dumps(dict(archive=seal,valid_slots_per_pair=[0,11],same_disk_restore=True,
                          incomplete_killed_writer_rejected=True,simulated_disk_full_rejected=True),indent=2))
