"""Point-in-time minute sampler shared by prospective replay and the watchdog."""
from collections import Counter,deque
from desk.market import PAIRS,D,Refused
from desk.engine import DAY
from .feasibility import measure,SIZES


class Trailing:
    def __init__(self):
        self.samples={p:deque() for p in PAIRS}
        self.days={p:Counter() for p in PAIRS}

    def add(self,b,r):
        """Forward costs take the first accepted receipt per UTC minute.

        These are ongoing marks, distinct from feasibility snapshots taken
        at fixed cutoffs using the last available book before each cutoff.
        """
        p=b['pair']
        t=b['received']//60000*60000
        q=self.samples[p]
        if q and q[-1][0]>=t:
            return
        values=[]
        for n in SIZES:
            try:
                values.append((D(n),measure(b,r,n)))
            except Refused:
                continue
        q.append((t,values))
        self.days[p][t//DAY]+=1
        oldest_day=t//DAY-30
        while q and q[0][0]//DAY<oldest_day:
            self.days[p].pop(q.popleft()[0]//DAY,None)

    def bands(self,now):
        day=now//DAY
        if any(self.days[p][d]<1368 for p in PAIRS for d in range(day-30,day)):
            return None
        result={}
        for p in PAIRS:
            by_size={D(n):[] for n in SIZES}
            for t,pairs in self.samples[p]:
                if (day-30)*DAY<=t<day*DAY:
                    for n,c in pairs:
                        by_size[n].append(c)
            result[p]=[[n,sorted(v)[(9*len(v)-1)//10]] for n,v in by_size.items() if v]
            if not result[p]:
                return None
        return result
