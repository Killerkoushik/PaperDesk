"""Optional isolated proposal comparison. No exchange data enters the model prompt."""
import sqlite3
from desk.market import D
from desk.fixtures import digest,encode
from .rules import rule
from .history import reference


class Budget:
    def __init__(self,path,cap=D(0)):
        if not cap.is_finite() or cap<0:
            raise ValueError('invalid cap')
        self.db=sqlite3.connect(path)
        with self.db:
            self.db.execute('CREATE TABLE IF NOT EXISTS budget(id INTEGER PRIMARY KEY, cap TEXT)')
            self.db.execute('CREATE TABLE IF NOT EXISTS calls(id TEXT PRIMARY KEY, reserve TEXT, actual TEXT, evidence TEXT)')
            self.db.execute('INSERT OR IGNORE INTO budget VALUES(1,?)',(str(cap),))
        self.cap=D(self.db.execute('SELECT cap FROM budget').fetchone()[0])
        if cap!=self.cap:
            raise ValueError('experiment cap is frozen')

    def reserve(self,key,amount,evidence):
        if amount is None or not amount.is_finite() or amount<=0 or not evidence.get('permitted') or not evidence.get('prices'):
            raise PermissionError('missing permission or price')
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            used=sum(D(row[0]) for row in self.db.execute('SELECT coalesce(actual,reserve) FROM calls'))
            if used+amount>self.cap:
                raise PermissionError('budget exhausted')
            self.db.execute('INSERT INTO calls VALUES(?,?,NULL,?)',(key,str(amount),encode(evidence)))

    def settle(self,key,cost):
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            row=self.db.execute('SELECT reserve FROM calls WHERE id=? AND actual IS NULL',(key,)).fetchone()
            if not row or not cost.is_finite() or not 0<=cost<=D(row[0]):
                raise ValueError('unresolved cost')
            self.db.execute('UPDATE calls SET actual=? WHERE id=?',(str(cost),key))


def propose(budget,key,model,prices,permitted,transport):
    prompt='Return JSON clauses [family,lookback] with join AND or OR. Families breakout, trend, reversion, momentum, volume, quiet. Lookbacks 5,10,20,50. Max three clauses.'
    evidence=dict(model=model,prompt=digest(prompt),prices=prices,permitted=permitted)
    budget.reserve(key,prices.get('worst_inr'),evidence)
    # An exception leaves the entire reservation outstanding, including retries.
    reply,actual=transport(model,prompt)
    budget.settle(key,actual)
    with budget.db:
        budget.db.execute('UPDATE calls SET evidence=? WHERE id=?',(encode(evidence|dict(reply=reply)),key))
    return rule(reply['clauses'],reply['join'])


def compare(panel,control,assisted,charges):
    if len(control)!=len(assisted) or len(control)>200 or not control or charges<0:
        raise ValueError('unmatched experiment')
    arms=[[reference(panel,r)['validation'] for r in arm] for arm in (control,assisted)]
    return dict(control=arms[0],assisted=arms[1],charges=charges,
                incremental=sum(v['net'] for v in arms[1])-sum(v['net'] for v in arms[0])-charges,
                requires_replication=True)


def openai_proposal(budget,key,model,prices,permitted):
    """Explicit opt-in. Only the constant grammar prompt is transmitted."""
    import json
    import os
    import re
    import time
    from http.client import HTTPSConnection
    if not permitted or not re.fullmatch(r'gpt-[a-z0-9.\-]+',model):
        raise PermissionError('unapproved model or input')
    if (prices.get('model')!=model or prices.get('valid_until',0)<=time.time() or
            not prices.get('source') or not prices.get('max_input_tokens')):
        raise PermissionError('missing price snapshot')
    rates=[D(prices[k]) for k in ('input_inr','output_inr')]
    if min(rates)<=0 or prices['max_input_tokens']<1024:
        raise PermissionError('unknown unit costs')
    worst=prices['max_input_tokens']*rates[0]+1024*rates[1]
    def send(model,prompt):
        body=json.dumps(dict(model=model,input=prompt,max_output_tokens=1024,
                             store=False,text=dict(format=dict(type='json_object'))))
        conn=HTTPSConnection('api.openai.com',timeout=45)
        try:
            conn.request('POST','/v1/responses',body,headers={
                'Authorization':'Bearer '+os.environ['OPENAI_API_KEY'],
                'Content-Type':'application/json'})
            response=conn.getresponse()
            if response.status!=200:
                raise OSError('provider request failed')
            data=json.loads(response.read(1000000))
        finally:
            conn.close()
        usage=data['usage']
        actual=usage['input_tokens']*rates[0]+usage['output_tokens']*rates[1]
        answer=next(v['text'] for msg in data['output'] for v in msg.get('content',[])
                    if v['type']=='output_text')
        try:
            value=json.loads(answer)
        except ValueError:
            value=dict(rejected=answer)
        return value,actual
    return propose(budget,key,model,prices|dict(worst_inr=worst),permitted,send)
