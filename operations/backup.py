"""Private, immutable backup generations. Only input under an explicit data directory."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import time

from .health import Health

CHUNK=4*1024*1024


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def sync(path):
    fd=os.open(path,os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write(file,data):
    with file.open('xb') as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def keyfile(path):
    if path is None:
        return None
    if path.is_symlink() or not path.is_file() or path.stat().st_mode&0o077 or path.stat().st_uid!=os.getuid():
        raise PermissionError('key requires private ownership')
    from cryptography.fernet import Fernet
    return Fernet(path.read_bytes().strip())


def snapshot(dbpath,temp):
    with closing(sqlite3.connect(dbpath.resolve().as_uri()+'?mode=ro',uri=True)) as src, \
         closing(sqlite3.connect(temp)) as dest:
        src.backup(dest)
        if dest.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
            raise ValueError('database integrity failure')


def check_paths(source,target):
    a,b=source.resolve(),target.resolve()
    if a.is_relative_to(b) or b.is_relative_to(a):
        raise ValueError('backup and input must be separate trees')
    if target.exists() or target.is_symlink():
        raise FileExistsError(target)
    if not target.parent.is_dir():
        raise ValueError('destination parent must already exist')


def backup(source,target,*,key=None,rehearsal=False):
    """Back up a closed data tree, or a writer-coordinated checkpoint."""
    check_paths(source,target)
    if not source.is_dir() or source.is_symlink():
        raise ValueError('invalid source')
    if not rehearsal and source.stat().st_dev==target.parent.stat().st_dev:
        raise ValueError('a separate mounted filesystem is required')
    if key and (key.resolve().is_relative_to(source.resolve()) or key.resolve().is_relative_to(target.parent.resolve())):
        raise ValueError('keep key off both source tree and backup destination')
    cipher=keyfile(key)
    records={}
    with tempfile.TemporaryDirectory(dir=target.parent) as staging, tempfile.TemporaryDirectory() as scratch:
        stage=Path(staging)
        for path in sorted(source.rglob('*')):
            if path.is_symlink():
                raise ValueError('backup links forbidden')
            if path.is_dir() or path.name.endswith(('-wal','-shm','-journal','.lock')):
                continue
            if not path.is_file() or path.name.startswith('.') or path.suffix in ('.key','.pem'):
                raise ValueError('unexpected file in data directory')
            file=path
            if path.suffix in ('.db','.sqlite'):
                file=Path(scratch)/str(len(records))
                snapshot(path,file)
            chunks=[]
            before=file.stat()
            with file.open('rb') as f:
                while data:=f.read(CHUNK):
                    payload=cipher.encrypt(data) if cipher else data
                    token=sha(payload)
                    if not (stage/token).exists():
                        write(stage/token,payload)
                    chunks.append(token)
            if file.stat().st_mtime_ns!=before.st_mtime_ns:
                raise ValueError('file changed during backup')
            records[str(path.relative_to(source))]=chunks
        if not records:
            raise ValueError('no data')
        manifest=json.dumps(dict(version=1,files=records,rehearsal=rehearsal),sort_keys=True).encode()
        if cipher:
            manifest=cipher.encrypt(manifest)
        write(stage/'manifest',manifest)
        anchor=sha(manifest)
        sync(stage)
        os.rename(stage,target)
        sync(target.parent)
    return anchor


def restore(source,target,anchor,*,key=None):
    check_paths(source,target)
    cipher=keyfile(key)
    manifest=(source/'manifest').read_bytes()
    if sha(manifest)!=anchor:
        raise ValueError('independent manifest digest mismatch')
    data=json.loads(cipher.decrypt(manifest) if cipher else manifest)
    if data['version']!=1 or not data['files']:
        raise ValueError('bad manifest')
    expected={'manifest'}
    with tempfile.TemporaryDirectory(dir=target.parent) as staging:
        stage=Path(staging)
        for name,chunks in data['files'].items():
            dest=stage/name
            if Path(name).is_absolute() or '..' in Path(name).parts:
                raise ValueError('unsafe path')
            dest.parent.mkdir(mode=0o700,exist_ok=True,parents=True)
            with dest.open('xb') as f:
                for token in chunks:
                    if len(token)!=64 or any(c not in '0123456789abcdef' for c in token):
                        raise ValueError('bad chunk name')
                    expected.add(token)
                    if (source/token).is_symlink():
                        raise ValueError('unexpected link')
                    payload=(source/token).read_bytes()
                    if sha(payload)!=token:
                        raise ValueError('damaged chunk')
                    f.write(cipher.decrypt(payload) if cipher else payload)
                f.flush()
                os.fsync(f.fileno())
            if dest.suffix in ('.db','.sqlite'):
                with closing(sqlite3.connect(dest.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
                    if db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]:
                        raise ValueError('database replay failed')
        if expected!={p.name for p in source.iterdir()}:
            raise ValueError('unexpected backup contents')
        sync(stage)
        os.rename(stage,target)
        sync(target.parent)
    return len(data['files'])


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['backup','restore'])
    parser.add_argument('source',type=Path)
    parser.add_argument('target',type=Path)
    parser.add_argument('--key',type=Path)
    parser.add_argument('--anchor')
    parser.add_argument('--rehearsal',action='store_true')
    args=parser.parse_args()
    os.umask(0o077)
    if args.action=='restore':
        if not args.anchor:
            parser.error('restore needs the independently retained --anchor')
        print(restore(args.source,args.target,args.anchor,key=args.key))
    else:
        print(backup(args.source,args.target,key=args.key,rehearsal=args.rehearsal))


if __name__=='__main__':
    main()
