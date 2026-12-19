"""Durable local health state and transactional notification queue. Times in UTC ms."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

DB='health.sqlite'
CODES={'worker','disk','clock','market','quality','news','backup','heartbeat','watchdog','archive'}
LEVELS={'info':0,'warning':1,'critical':2}


def status(root,now):
    """Read only. Missing or corrupt telemetry never reports healthy."""
    result=dict(state='unknown',free_percent=None,pending=0,restarts=0,
                last_backup_ms=None,last_beat_ms=None)
    try:
        path=(Path(root)/DB).resolve().as_uri()+'?mode=ro'
        with closing(sqlite3.connect(path,uri=True,timeout=.25)) as db:
            values=dict(db.execute('SELECT name,value FROM metric'))
            alarms=dict(db.execute('SELECT name,level FROM alarm'))
            result.update({k:values[k] for k in values if k in result})
            result['pending']=db.execute("SELECT count(*) FROM outbox WHERE sent IS NULL AND kind='alert'").fetchone()[0]
            beat=result['last_beat_ms']
            if beat is not None:
                result['state']='offline' if not 0<=now-beat<=90000 else max(
                    alarms.values(),key=LEVELS.get,default='healthy')
    except (sqlite3.Error,ValueError,KeyError,TypeError):
        result['state']='unknown'
    return result


class Health:
    def __init__(self,root):
        self.root=Path(root)
        self.root.mkdir(mode=0o700,parents=True,exist_ok=True)
        self.db=sqlite3.connect(self.root/DB)
        self.db.execute('PRAGMA synchronous=FULL')
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS metric(name TEXT PRIMARY KEY,value NUMERIC);
        CREATE TABLE IF NOT EXISTS alarm(name TEXT PRIMARY KEY,level TEXT);
        CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT,
            body TEXT, created INTEGER,due INTEGER,attempts INTEGER DEFAULT 0,sent INTEGER);
        CREATE INDEX IF NOT EXISTS queue_due ON outbox(sent,due);
        """)

    def __enter__(self):
        return self

    def __exit__(self,*args):
        self.db.close()

    def _set(self,name,value):
        self.db.execute('INSERT OR REPLACE INTO metric VALUES(?,?)',(name,value))

    def _increment(self,name):
        self.db.execute('INSERT INTO metric VALUES(?,1) ON CONFLICT(name) DO UPDATE SET value=value+1',(name,))
        return self.db.execute('SELECT value FROM metric WHERE name=?',(name,)).fetchone()[0]

    def _queue(self,kind,body,now):
        self.db.execute('INSERT INTO outbox(kind,body,created,due) VALUES(?,?,?,?)',
                        (kind,json.dumps(body,sort_keys=True),now,now))

    def _alarm(self,code,level,now):
        if code not in CODES or (level is not None and level not in ('warning','critical')):
            raise ValueError('invalid health event')
        old=self.db.execute('SELECT level FROM alarm WHERE name=?',(code,)).fetchone()
        if (old[0] if old else None)==level:
            return
        if level:
            self.db.execute('INSERT OR REPLACE INTO alarm VALUES(?,?)',(code,level))
        else:
            self.db.execute('DELETE FROM alarm WHERE name=?',(code,))
        self._queue('alert',dict(code=code,level=level or 'info',state='open' if level else 'resolved',at_ms=now),now)

    def alarm(self,code,level,now):
        with self.db:
            self._alarm(code,level,now)

    def restart(self,now,hung=False):
        with self.db:
            self._increment('restarts')
            self._alarm('watchdog' if hung else 'worker','critical',now)

    def disk(self,percent,now):
        if not 0<=percent<=100:
            raise ValueError('invalid disk measurement')
        with self.db:
            self._set('free_percent',round(percent,2))
            self._alarm('disk','critical' if percent<=10 else 'warning' if percent<=20 else None,now)
        return percent>10

    def backup(self,now):
        with self.db:
            self._set('last_backup_ms',now)
            self._alarm('backup',None,now)

    def beat(self,now):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            self._set('last_beat_ms',now)
            for name in ('worker','watchdog','heartbeat'):
                self._alarm(name,None,now)
            last=self.db.execute("SELECT value FROM metric WHERE name='ping'").fetchone()
            if not last or now-last[0]>=60000:
                self._set('ping',now)
                # Only a current beat can reach the independent heartbeat receiver.
                self.db.execute("DELETE FROM outbox WHERE kind='heartbeat' AND sent IS NULL")
                self._queue('heartbeat',dict(ok=True,counter=self._increment('counter')),now)
                self.db.execute('DELETE FROM outbox WHERE sent IS NOT NULL AND sent<?',(now-30*86400000,))

    def monitor(self,now):
        last=status(self.root,now)['last_beat_ms']
        if last is None or not 0<=now-last<=90000:
            self.alarm('heartbeat','critical',now)

    def inspect(self,snapshot,now):
        markets=list(snapshot.get('markets',{}).values())
        with self.db:
            self._alarm('market',None if len(markets)==3 and all(
                m.get('state')=='fresh' for m in markets) else 'critical',now)
            self._alarm('quality','warning' if any(m.get('quality')!='valid' for m in markets) else None,now)

    def deliver(self,send,now,limit=10):
        """Single dispatcher. At-least-once delivery, with a stable idempotency key."""
        sent=0
        rows=self.db.execute("""SELECT id,kind,body,created,attempts FROM outbox
            WHERE sent IS NULL AND due<=? ORDER BY kind DESC,id LIMIT ?""",(now,limit)).fetchall()
        for idx,kind,body,created,attempts in rows:
            if kind=='heartbeat' and not 0<=now-created<60000:
                with self.db:
                    self.db.execute('DELETE FROM outbox WHERE id=?',(idx,))
                continue
            try:
                ok=send(kind,json.loads(body),idx) is True
            except (OSError,ValueError):
                ok=False
            with self.db:
                if ok:
                    sent+=1
                    self.db.execute('UPDATE outbox SET sent=? WHERE id=?',(now,idx))
                else:
                    delay=min(300,5*2**min(attempts,6))*1000
                    self.db.execute('UPDATE outbox SET attempts=attempts+1,due=? WHERE id=?',(now+delay,idx))
        return sent
