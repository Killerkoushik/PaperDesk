import ctypes as c
from math import sqrt, isfinite, nextafter, inf
from pathlib import Path
from statistics import mean
import tempfile
import subprocess
from time import perf_counter
from .statistics import BLOCKS,HORIZONS,DELTA,DRAWS
from desk.fixtures import digest,encode,decode,immutable


class Day(c.Structure):
    _fields_=[('x',c.c_double),('held',c.c_int),('cycles',c.c_int)]


def compile_engine():
    with tempfile.TemporaryDirectory() as t:
        dest=Path(t)/'power.so'
        subprocess.run(['gcc','-O3','-std=c11','-shared','-fPIC','-fopenmp',
                        str(Path(__file__).with_suffix('.c')),'-o',str(dest)],check=True)
        func=c.CDLL(str(dest)).simulate
        func.restype=None
        func.argtypes=[c.POINTER(Day),c.c_int,c.c_int,c.c_int,c.c_double,c.c_double,
                       c.c_uint64,c.c_int,c.POINTER(c.c_double),c.POINTER(c.c_int)]
        return func


def estimate(engine,series,h,b,fixed,seed,*,benchmark=False):
    if h not in HORIZONS or b not in BLOCKS or len(series)<28:
        raise ValueError('invalid bootstrap dimensions')
    n=32 if benchmark else DRAWS
    data=(Day*len(series))(*(Day(float(x),held,cycle) for x,held,cycle in series))
    cuts,counts=(c.c_double*n)(),(c.c_int*n)()
    start=perf_counter()
    engine(data,len(series),h,b,float(fixed),float(DELTA),seed,n,cuts,counts)
    if benchmark:
        return dict(benchmark_only=True,paths=n,seconds=perf_counter()-start)
    critical=sorted(v if count>=30 else inf for v,count in zip(cuts,counts))
    p=sum(v<float(DELTA) for v in critical)/n
    effect=critical[7999]
    return dict(seed=seed,block=b,paths=n,replicates=n,cycles=sum(v>=30 for v in counts)/n,
                support=sum(v<float(DELTA) for v in cuts)/n,joint=p,
                standard_error=sqrt(p*(1-p)/n),
                curve={str(d):sum(v<d for v in critical)/n for d in (.00005,.0001,.0002,.0004)},
                smallest_effect=max(0.,nextafter(effect,inf)) if isfinite(effect) else None)


def plan(engine,windows,frequency,setup,capital,seed,cache):
    series=sum(windows,[])
    if not series or frequency is None or not any(v[1] for v in series) or len({v[0] for v in series})<2:
        return []
    best=max(range(len(windows)),key=lambda i:mean(v[0] for v in windows[i]))
    omitted=sum([w for i,w in enumerate(windows) if i!=best],[])
    cache.mkdir(exist_ok=True)
    rows=[]
    for h in HORIZONS:
        def run(data,b):
            key=digest(encode([digest(Path(__file__).with_suffix('.c').read_text()),
                               data,h,b,setup,capital,seed,str(DELTA)]))
            path=cache/(key+'.json')
            if not path.exists():
                immutable(path,encode(estimate(engine,data,h,b,setup/capital,seed+h+b)))
            return decode(path.read_text())
        checks=[run(series,b) for b in BLOCKS]
        passes=[r['joint']>=.8 for r in checks]
        expected=frequency*h/365
        rows.append(dict(horizon=h,expected=expected,checks=checks,
                         reversal=len(set(passes))>1,passed=all(passes) and expected>=30,
                         strongest_omitted=run(omitted,14) if len(omitted)>=28 and
                         any(v[1] for v in omitted) else None))
    return rows
