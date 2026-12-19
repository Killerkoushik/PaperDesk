"""Scheduled, verified backups of an offline worker directory. No automatic pruning."""
import argparse
from datetime import datetime,timezone
import os
from pathlib import Path
import tempfile
import time

from .backup import backup,restore,write,sync
from .health import Health
from .runtime import exclusive


def maintain(root,drive,mode,key=None,*,rehearsal=False,now=None):
    now=time.time_ns()//1000000 if now is None else now
    date=datetime.fromtimestamp(now/1000,timezone.utc)
    if mode not in ('nightly','weekly','drill'):
        raise ValueError('unknown schedule')
    if mode in ('weekly','drill') and not key:
        raise ValueError('weekly generations need encryption')
    with Health(root) as health:
        try:
            if not rehearsal and (not drive.is_mount() or drive.stat().st_dev==root.stat().st_dev):
                raise ValueError('backup volume is absent or on the source filesystem')
            if drive.resolve().is_relative_to(root.resolve()):
                raise ValueError('unsafe backup destination')
            anchors=root.parent/(root.name+'-anchors')
            anchors.mkdir(mode=0o700,exist_ok=True)
            if mode=='drill':
                path=max(anchors.glob('weekly-*.sha256'))
                target=drive/path.stem
                checksum=path.read_text().strip()
            else:
                name=mode+'-'+date.strftime('%Y%m%dT%H%M%S%fZ')
                target=drive/name
                with exclusive(root,'checkpoint'):
                    checksum=backup(root,target,key=key,rehearsal=rehearsal)
                write(anchors/(name+'.sha256'),checksum.encode())
                sync(anchors)
            with tempfile.TemporaryDirectory() as tmp:
                count=restore(target,Path(tmp)/'restored',checksum,key=key)
            if mode!='drill':
                health.backup(now)
            else:
                health.alarm('backup',None,now)
            return dict(generation=target.name,verified_files=count,sha256=checksum)
        except Exception:
            health.alarm('backup','critical',now)
            raise


if __name__=='__main__':
    os.umask(0o077)
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode',choices=('nightly','weekly','drill'))
    parser.add_argument('root',type=Path)
    parser.add_argument('drive',type=Path)
    parser.add_argument('--key',type=Path)
    parser.add_argument('--rehearsal',action='store_true')
    args=parser.parse_args()
    print(maintain(args.root,args.drive,args.mode,args.key,rehearsal=args.rehearsal))
