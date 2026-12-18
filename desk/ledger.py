"""Append input first. SQLite commits all scenarios and the event chain together."""
import fcntl
import os
import hashlib
import hmac
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from . import engine, intel
from .fixtures import collect, load, encode, decode, digest, immutable, SOURCES, T
from .market import D

BOOKS = ('2000','1000','reserve')
GENESIS = '0'*64


def config(home):
    code = {p.name:digest(p.read_text()) for p in sorted(Path(__file__).parent.glob('*.py'))}
    return dict(run='offline-v3.3', strategy=digest('scripted fixture only'),
                code=code, python=sys.version, sqlite=sqlite3.sqlite_version,
                sources=SOURCES, seed=0, capital=BOOKS,
                manifest=digest((home/'raw/manifest.json').read_text()))


def credentials(password, salt):
    return hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex()


def initialize(home, password=None):
    home.mkdir(mode=0o700)
    collect(home/'raw')
    (home/'inputs').mkdir(mode=0o700)
    salt = os.urandom(16).hex() if password else None
    operator = dict(salt=salt,key=credentials(password,salt)) if password else None
    manifest = encode(dict(config(home),operator=operator))
    immutable(home/'config.json', manifest)
    db = sqlite3.connect(home/'ledger.sqlite')
    with db:
        db.execute('CREATE TABLE meta(config TEXT PRIMARY KEY)')
        db.execute('INSERT INTO meta VALUES (?)',(digest(manifest),))
        db.execute('CREATE TABLE events(id INTEGER PRIMARY KEY, input TEXT, result TEXT, hash TEXT)')
    db.close()


def blank():
    return dict(cursor=0, books={k:engine.initial(2000 if k=='reserve' else int(k), k=='reserve')
                                for k in BOOKS}, intel=dict(queue=[],claims={},polls=[],last={}))


def reduce(state, cmd, stream):
    if cmd=='next':
        e = stream[state['cursor']]
        state['cursor'] += 1
    elif cmd in ('research','restart','pause','resume'):
        e = dict(kind=cmd,now=state['books']['2000']['now'] or T)
    else:
        raise ValueError('invalid command')
    reasons = {}
    for name,s in state['books'].items():
        reasons[name] = cmd if cmd=='research' else engine.apply(s,e)
        closed = sum(t['net'] for t in s['trades'])
        pending = s['position']
        debit = pending['buy']+pending['fee'] if pending else 0
        if s['cash'] < 0 or s['cash']+s['withheld']+debit != s['start']+closed:
            raise ValueError('unreconciled')
    intel.observe(state['intel'], e, state['books']['2000'])
    return encode(dict(input_digest=digest(encode(e)), kind=e['kind'], reasons=reasons,
                       decision=e.get('decision'), state=state))


def durable(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        f.write(data.encode())
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)
    fd = os.open(path.parent,os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


class Ledger:
    def __init__(self, home, restoring=False):
        self.home = home
        self.lock = (home/'config.json').open()
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX|fcntl.LOCK_NB)
            raw = self.lock.read()
            self.operator = decode(raw)['operator']
            if raw != encode(dict(config(home),operator=self.operator)):
                raise ValueError('configuration or source drift')
            self.run = digest(raw)
            self.stream = load(home/'raw')
            self.db = sqlite3.connect((home/'ledger.sqlite').as_uri()+'?mode=rw',uri=True)
            self.db.execute('PRAGMA synchronous=FULL')
            self.state, self.head, self.count = self.verify()
            journal = home/'inputs'
            remaining = len(list(journal.glob('*.json')))-self.count
            if remaining > 1 and not restoring:
                raise ValueError('ledger truncated')
            for _ in range(remaining):
                record = decode(self.path(self.count).read_text())
                self.commit(record['cmd'], recover=True)
            if len(list(journal.glob('*.json'))) != self.count:
                raise ValueError('journal mismatch')
            if self.state['cursor'] and any(s['intent'] or s['position'] or s['latest']
                                           for s in self.state['books'].values()):
                self.commit('restart')
        except BaseException:
            self.close()
            raise

    def authorize(self,password):
        return bool(self.operator and hmac.compare_digest(self.operator['key'],
                    credentials(password,self.operator['salt'])))

    def path(self, n):
        return self.home/'inputs'/f'{n:08}.json'

    def close(self):
        if hasattr(self,'db'):
            self.db.close()
        self.lock.close()

    def verify(self, conn=None):
        if digest((self.home/'config.json').read_text()) != self.run or load(self.home/'raw') != self.stream:
            raise ValueError('source or configuration changed')
        db = conn or self.db
        if (db.execute('PRAGMA integrity_check').fetchall()!=[('ok',)] or
                db.execute('SELECT * FROM meta').fetchall()!=[(self.run,)]):
            raise ValueError('ledger integrity failure')
        state, head, count = blank(), GENESIS, 0
        for idx,raw,result,h in db.execute('SELECT * FROM events ORDER BY id'):
            cmd = decode(raw)['cmd']
            if (idx != count or raw != self.path(idx).read_text() or
                    raw != encode(dict(cmd=cmd,previous=head,run=self.run)) or
                    result != reduce(state,cmd,self.stream) or digest(raw+result)!=h):
                raise ValueError('replay mismatch')
            count += 1
            head = h
        if hasattr(self,'head') and head != self.head:
            raise ValueError('truncated ledger')
        return state, head, count

    def stage(self,cmd):
        state = decode(encode(self.state))
        result = reduce(state,cmd,self.stream)
        raw = encode(dict(cmd=cmd,previous=self.head,run=self.run))
        return state,raw,result,digest(raw+result)

    def commit(self,cmd,recover=False):
        state,raw,result,h = self.stage(cmd)
        path = self.path(self.count)
        if recover:
            if path.read_text()!=raw:
                raise ValueError('invalid pending input')
        elif path.exists():
            raise ValueError('restart required')
        else:
            durable(path,raw)
        with self.db:
            self.db.execute('INSERT INTO events VALUES (?,?,?,?)',(self.count,raw,result,h))
        self.state, self.head = state,h
        self.count += 1
        return decode(result)['reasons']

    def snapshot(self):
        tmp = self.home/'snapshot.tmp'
        db = sqlite3.connect(tmp)
        try:
            self.db.backup(db)
            self.verify(db)
        finally:
            db.close()
        os.replace(tmp,self.home/'snapshot.sqlite')

    def report(self):
        books = {}
        for key,s in self.state['books'].items():
            trades = s['trades']
            stats = {k:s[k] for k in ('cash','equity','fees','tax','withheld','daily',
                     'manual','retired','gaps','position','exit','intent','skipped','opening','epoch')}
            stats['closed'] = len(trades)
            stats['after_tax_closed_pnl'] = sum(t['net'] for t in trades)-s['tax']
            for k in ('gross_r','net_r'):
                stats['mean_'+k] = sum(t[k] for t in trades)/len(trades) if trades else None
            books[key] = stats
        return dict(mode='synthetic only', active_cash=2000, stage=1,
                    blocked=['unverified venue rights and charges','no measured coverage',
                             'no calibration or qualifying run'], gpt_budget=0,
                    cursor=self.state['cursor'], total=len(self.stream), head=self.head, books=books)

    def evidence(self):
        rows = []
        for idx,result,h in self.db.execute('SELECT id,result,hash FROM events ORDER BY id'):
            item = decode(result)
            s = item.pop('state')['books']['2000']
            rows.append(dict(id=idx, **item, cash=s['cash'], now=s['now'],hash=h))
        return dict(events=rows,trades=self.state['books']['2000']['trades'],
                    intelligence=self.state['intel'],sources=SOURCES)


def restore(home, dest):
    """Use an offline snapshot plus the complete journal. Never overwrite a run."""
    with (home/'config.json').open() as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        dest.mkdir(mode=0o700)
        for name in ('inputs','raw'):
            shutil.copytree(home/name,dest/name)
        shutil.copy2(home/'config.json',dest/'config.json')
        shutil.copy2(home/'snapshot.sqlite',dest/'ledger.sqlite')
        ledger = Ledger(dest, restoring=True)
        try:
            ledger.commit('pause')
            ledger.snapshot()
            return ledger.report()
        finally:
            ledger.close()
