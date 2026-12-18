"""Separate validator entry point. Recompute from raw captures under a distinct UID."""
import os
from pathlib import Path
import stat
import tempfile
from desk.fixtures import encode,decode,digest,immutable
from desk.market import PAIRS
from . import protocol as api
from .capture import daily_history,measured
from .calibration import run
from .rules import rule

POLICY=Path('/etc/paperdesk/roles.json')


def trusted(path,uid):
    meta=path.lstat()
    if meta.st_uid!=uid or meta.st_mode&0o022 or not stat.S_ISREG(meta.st_mode):
        raise PermissionError('untrusted authority record')
    return decode(path.read_text())


def roles(name):
    cfg=trusted(POLICY,0)
    uids=[cfg[k] for k in ('research','validator','execution','operator','collector')]
    if len(set(uids))!=5 or os.getuid()!=cfg[name]:
        raise PermissionError('isolated service identity required')
    return cfg


def commitment(version,start,horizon,history,costs,seed,setup,daily):
    return digest(encode([version,start,horizon,history,costs,seed,setup,daily,api.fingerprint()]))


def verify_record(path,*args):
    cfg=roles('execution')
    if Path(path).resolve()!=Path(cfg['record']).resolve():
        raise PermissionError('unexpected authorization')
    record=trusted(Path(path),cfg['validator'])
    if record['commitment']!=commitment(*args):
        raise PermissionError('unapproved finalist or timing')


def validate(folder,archive,policy_path,start):
    cfg=roles('validator')
    policy=trusted(policy_path,cfg['operator'])
    m,bars=api.inputs(folder)
    decision=trusted(folder/'decision.json',cfg['operator'])
    locked=trusted(Path(cfg['registration']),cfg['operator'])
    if (m['synthetic'] or m['rights']!=digest(encode(policy)) or
        locked['manifest']!=digest(encode(m)) or decision.get('action')!='proceed' or
        decision.get('manifest')!=locked['manifest'] or start!=decision['start']):
        raise PermissionError('unapproved campaign')
    # No research-provided power caches, scores, calibration or signal flags.
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)
        api.write(work,'manifest',m)
        api.write(work,'history',bars)
        api.write(work,'decision',decision)
        anchor=trusted(Path(cfg['archive_seal']),cfg['operator'])
        measured_report=api.measure(work,measured(archive,policy,m['start'],anchor),
                                    daily_history(archive,policy,anchor))
        if encode(measured_report)!=encode(api.read(folder,'measurement')):
            raise ValueError('measurement discrepancy')
        refs=api.references(work)
        api.power(work,refs)
        winner=api.select(work)
        for key in ('references','selection','power'):
            if encode(api.read(work,key))!=encode(api.read(folder,key)):
                raise ValueError(key+' failed independent replay')
        if not winner:
            raise ValueError('no finalist')
        horizon=api.read(work,'final_power')['horizon']
        if not horizon or not run(work,m,measured_report['costs'])['passed']:
            raise ValueError('power or calibration failed')
        candidate=next(v for v in m['candidates'] if v['version']==winner)
        if rule(candidate['clauses'],candidate['join'])!=candidate:
            raise ValueError('altered rule')
        history={p:bars[p][-220:] for p in PAIRS}
        key=commitment(candidate,start,horizon,history,measured_report['costs']['base'],
                       m['seed'],m['setup'],m['daily'])
        immutable(Path(cfg['record']),encode(dict(commitment=key,version=winner,
                  horizon=horizon,start=start,manifest=locked['manifest'])))
        Path(cfg['record']).chmod(0o444)
