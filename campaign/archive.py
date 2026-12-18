"""Attempt log plus an independent operator commitment for closed captures."""
import os
import sqlite3
from contextlib import closing
from desk.fixtures import immutable, encode, decode, digest


class Journal:
    def __init__(self,root):
        self.root=root
        self.db=sqlite3.connect(root/'attempts.sqlite')
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.execute("""CREATE TABLE IF NOT EXISTS attempts(
            id INTEGER PRIMARY KEY, scheduled INTEGER, kind TEXT, pair TEXT,
            received INTEGER, sha TEXT, bytes INTEGER)""")

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.db.close()

    def begin(self,scheduled,kind,pair):
        with self.db:
            return self.db.execute('INSERT INTO attempts(scheduled,kind,pair) VALUES(?,?,?)',
                                   (scheduled,kind,pair)).lastrowid

    def finish(self,i,row):
        at=row['received']
        text=encode(row|dict(attempt=i))
        sha=digest(text)
        shard=self.root/str(at//3600000)
        shard.mkdir(exist_ok=True)
        name=f'{at}-{sha}.json'
        temp=shard/(name+'.pending')
        immutable(temp,text)
        os.link(temp,shard/name)
        temp.unlink()
        for directory in (shard,self.root):
            fd=os.open(directory,os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        with self.db:
            if self.db.execute("""UPDATE attempts SET received=?,sha=?,bytes=?
                    WHERE id=? AND kind=? AND pair=? AND sha IS NULL""",
                    (at,sha,len(text.encode()),i,row['kind'],row['pair'])).rowcount!=1:
                raise ValueError('invalid attempt')


def checked(root,anchor=None):
    """Exhaust the iterator before accepting any derived result."""
    path=root/'attempts.sqlite'
    head=''
    count=failed=size=0
    previous=-1
    with closing(sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        for entry in db.execute('SELECT id,scheduled,kind,pair,received,sha,bytes FROM attempts ORDER BY id'):
            i,scheduled,kind,pair,at,sha,length=entry
            if i!=count+1 or at is None or at<previous:
                raise ValueError(f'missing, incomplete or unordered attempt {i}')
            previous=at
            path=root/str(at//3600000)/f'{at}-{sha}.json'
            if not path.is_file() or path.is_symlink():
                raise ValueError(f'missing capture {i}')
            raw=path.read_bytes()
            if len(raw)!=length or digest(raw.decode())!=sha:
                raise ValueError(f'altered capture {i}')
            row=decode(raw)
            if (row['attempt'],row['kind'],row['pair'],row['received'])!=(i,kind,pair,at):
                raise ValueError('attempt mismatch')
            if row['success'] is False:
                if not row.get('error_type'):
                    raise ValueError('untyped failure')
                failed+=1
            elif row['success'] is not True or digest(row['raw'])!=row['sha256']:
                raise ValueError('payload mismatch')
            head=digest(head+encode(entry))
            count+=1
            size+=length
            yield row
    if not count or sum(1 for _ in root.glob('[0-9]*/*.json'))!=count or any(root.glob('[0-9]*/*.pending')):
        raise ValueError('empty archive or unmatched record')
    result=dict(attempts=count,failed=failed,bytes=size,head=head)
    if anchor is not None and result!=anchor:
        raise ValueError('operator commitment mismatch')
    return result


def _scan(root,anchor=None):
    stream=checked(root,anchor)
    while True:
        try:
            next(stream)
        except StopIteration as end:
            return end.value


def seal(root,path):
    if path.resolve().is_relative_to(root.resolve()):
        raise ValueError('operator commitment must be outside capture directory')
    result=_scan(root)
    immutable(path,encode(result))
    return result


def verify(root,path):
    anchor=decode(path.read_text())
    if not isinstance(anchor,dict) or not anchor:
        raise ValueError("invalid operator commitment")
    return _scan(root,anchor)
