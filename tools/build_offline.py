"""Build a verified Paper Desk offline ZIP from project sources and synthetic fixtures."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT=Path(__file__).resolve().parents[1]
NAME='PaperDesk-v3.3-offline-r2'
CHECKS={
    'tests.txt':['-m','unittest','-v'],
    'desk.txt':['-m','desk','demo'],
    'collector.txt':['review/phase-0-2/collector_check.py'],
    'drills.json':['review/phase-0-3/drills.py'],
    'isolation.txt':['review/phase-0-audit/check_isolation.py'],
    'recovery.json':['-m','operations.recovery'],
    'faults.json':['-m','operations.faults'],
    'integration.json':['-m','operations.rehearse','../rehearsal'],
    'campaign.txt':['-u','-m','campaign.check','../fresh'],
    'replay.json':['-m','campaign','audit','../fresh/observation'],
}


def run(root,*args,output=None):
    print('Checking',*args,flush=True)
    env=dict(PATH=os.environ['PATH'],PYTHONPATH='.',PYTHONDONTWRITEBYTECODE='1',HOME=str(root.parent))
    proc=subprocess.run(args,cwd=root,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
    if proc.returncode:
        raise RuntimeError(proc.stdout.decode(errors='replace')[-3000:])
    if output:
        (root/'verification'/output).write_bytes(proc.stdout)


def files(root):
    for p in sorted(root.rglob('*')):
        if p.is_symlink():
            raise ValueError(f'unexpected symlink {p}')
        if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc':
            yield p


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def digest_list(root):
    return ''.join(f'{sha(p)}  {p.relative_to(root)}\n' for p in files(root)
                   if p!=root/'SHA256SUMS')


def package(root,out):
    checks=root/'verification'
    for name in CHECKS:
        if not (checks/name).stat().st_size:
            raise ValueError(f'missing evidence {name}')
    if 'OK' not in (checks/'tests.txt').read_text().splitlines():
        raise ValueError('suite did not pass')
    if json.loads((checks/'drills.json').read_text())!=json.loads((root/'review/phase-0-3/results.json').read_text()):
        raise ValueError('drill evidence changed')
    recovery=json.loads((checks/'recovery.json').read_text())
    if not (recovery['raw_verified'] and recovery['seconds']<=120 and
            recovery['restarts']==1 and recovery['duplicate_slots']==0):
        raise ValueError('recovery target missed')
    fault=json.loads((checks/'faults.json').read_text())
    if fault['external_deliveries'] or set(fault['local_alert_codes'])!={'market','quality','clock','news'}:
        raise ValueError('notification rehearsal failed')
    rehearsal=json.loads((checks/'integration.json').read_text())
    if not (rehearsal['source']=='synthetic' and rehearsal['eligible'] is False
            and rehearsal['rebuilt'] and rehearsal['restored'] and
            rehearsal['historical_hours']==dict.fromkeys(('BTC/INR','ETH/INR','SOL/INR'),14040)):
        raise ValueError('offline integration evidence incomplete')
    fresh=root.parent/'fresh'
    replay=json.loads((checks/'replay.json').read_text())
    if not replay['terminal'] or any(v['level']!='R1' for v in replay['terminal'].values()):
        raise ValueError('negative control failed')
    shutil.copytree(fresh,checks/'campaign',ignore=shutil.ignore_patterns('cache'))
    (root/'SHA256SUMS').write_text(digest_list(root))
    archive=root.parent/(NAME+'.zip')
    with zipfile.ZipFile(archive,'x',compression=zipfile.ZIP_DEFLATED) as z:
        for p in files(root):
            z.write(p,Path('PaperDesk')/p.relative_to(root))
    with tempfile.TemporaryDirectory() as tmp:
        with zipfile.ZipFile(archive) as z:
            z.extractall(tmp)
        clean=Path(tmp)/'PaperDesk'
        if digest_list(clean)!=(root/'SHA256SUMS').read_text():
            raise ValueError('extraction mismatch')
        run(clean,sys.executable,'-m','dashboard','--export','../standalone.html')
        if sha(clean.parent/'standalone.html')!=sha(clean/'PaperDesk.html'):
            raise ValueError('standalone mismatch')
        run(clean,sys.executable,'-m','campaign','audit','verification/campaign/observation')
    out.mkdir(exist_ok=True,parents=True)
    target=out/archive.name
    with target.open('xb') as dest, archive.open('rb') as src:
        shutil.copyfileobj(src,dest)
    (out/(archive.name+'.sha256')).write_text(f'{sha(target)}  {target.name}\n')
    print('Verified',target)


def main():
    with tempfile.TemporaryDirectory() as work:
        root=Path(work)/'PaperDesk'
        (root/'verification').mkdir(parents=True)
        allowed=(ROOT/'tools/offline-inputs.txt').read_text().splitlines()
        for name in allowed+['README.md','Paper-Desk-v3.3-Build-and-Live-Pilot-Roadmap.md',
                            'START-HERE.md','tools/build_offline.py','tools/offline-inputs.txt']:
            src=ROOT/name
            if src.resolve()!=src or not src.is_relative_to(ROOT) or not src.is_file():
                raise ValueError(f'unsafe or missing build input {name}')
            dest=root/name
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(src,dest)
        for script in ('app.js','feeds.js','stream.js','news.js'):
            run(root,'node','--check','dashboard/'+script)
        run(root,'bash','-n','deploy/provision.sh')
        run(root,sys.executable,'-m','dashboard','--export','PaperDesk.html')
        for name,args in CHECKS.items():
            run(root,sys.executable,*args,output=name)
        package(root,Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'dist')


if __name__=='__main__':
    main()
