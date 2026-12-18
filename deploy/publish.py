"""Grant named read-only ACLs to immutable inputs. Run as their owner."""
import argparse
import os
from pathlib import Path
import subprocess
import time


def grant(path,roles):
    if path.is_symlink() or path.stat().st_uid!=os.getuid():
        raise PermissionError(str(path))
    rights='rx' if path.is_dir() else 'r'
    subprocess.run(['setfacl','-m',','.join('u:paper-'+r+':'+rights for r in roles),str(path)],check=True)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('source',type=Path)
    parser.add_argument('readers',nargs='+',choices=('execution','collector','validator','operator','research'))
    parser.add_argument('--follow',action='store_true')
    args=parser.parse_args()
    if os.getuid()==0:
        parser.error('run as the file owner, never root')
    seen=set()
    while True:
        if args.source.exists():
            items=[args.source]
            if args.source.is_dir():
                if args.follow and seen:
                    h=int(time.time()//3600)
                    dirs=[args.source/str(k) for k in (h-1,h)]
                    items+=dirs+[p for d in dirs for p in d.glob('*.json')]
                else:
                    items.extend(args.source.rglob('*'))
            new=[]
            for p in items:
                if p in seen or not p.exists() or p.is_symlink():
                    continue
                if p.is_dir():
                    grant(p,args.readers)
                elif (p.suffix=='.json' or (not args.follow and p.name=='attempts.sqlite')) and not p.stat().st_mode&0o222:
                    new.append(p)
                else:
                    continue
                seen.add(p)
            for i in range(0,len(new),256):
                batch=new[i:i+256]
                if any(p.stat().st_uid!=os.getuid() for p in batch):
                    raise PermissionError('different owner')
                spec=','.join('u:paper-'+r+':r' for r in args.readers)
                subprocess.run(['setfacl','-m',spec,*map(str,batch)],check=True)
        if not args.follow:
            return
        time.sleep(.25)


if __name__=='__main__':
    main()
