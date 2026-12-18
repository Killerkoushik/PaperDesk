"""Local chronyd evidence. Replay never queries the running daemon."""
from decimal import Decimal, InvalidOperation, ROUND_CEILING
import subprocess
import time


def stamp():
    return time.time_ns()//1_000_000,time.monotonic_ns()//1_000_000


def tracking():
    # Only the local Unix socket. No fallback to a remote command server.
    try:
        return subprocess.run(['/usr/bin/chronyc','-n','-c','-h','/run/chrony/chronyd.sock','tracking'],
                              check=True,timeout=1,capture_output=True,text=True,
                              env={'LC_ALL':'C'}).stdout.strip()
    except (OSError,subprocess.SubprocessError) as exc:
        raise ValueError('clock tracking unavailable') from exc


def uncertainty(row,policy):
    """Round chrony's root distance plus absolute remaining correction up to ms."""
    reference=policy.get('clock_source_verified')
    if not isinstance(reference,str) or not reference.strip():
        raise ValueError('missing clock source evidence')
    for key in ('sent','received','checked','sent_mono','received_mono','checked_mono'):
        if type(row.get(key)) is not int:
            raise ValueError('missing timing evidence')
    margin=0
    for start,end in [('sent','received'),('received','checked')]:
        elapsed=row[end+'_mono']-row[start+'_mono']
        wall=row[end]-row[start]
        if min(wall,elapsed)<0 or (end=='checked' and elapsed>1000):
            raise ValueError('invalid clock interval')
        margin+=abs(elapsed-wall)
    report=row.get('tracking')
    if not isinstance(report,str):
        raise ValueError('missing tracking report')
    fields=report.split(',')
    if len(fields) not in (13,14) or fields[-1]!='Normal' or fields[0] in ('7F7F0101','00000000'):
        raise ValueError('unsynchronized clock')
    try:
        stratum=int(fields[-12])
        update,offset,delay,dispersion=map(Decimal,(fields[-11],fields[-10],fields[-4],fields[-3]))
    except (ValueError,InvalidOperation) as exc:
        raise ValueError('malformed clock evidence') from exc
    if not all(v.is_finite() for v in (update,offset,delay,dispersion)) or not (
            1<=stratum<=15 and delay>=0 and dispersion>=0 and
            0<=row['checked']-update*1000<=60000):
        raise ValueError('stale or invalid clock evidence')
    bound=(abs(offset)+delay/2+dispersion)*1000+margin
    limit=policy.get('uncertainty_ms')
    if type(limit) is not int or not 0<=bound<=limit<=250:
        raise ValueError('clock uncertainty exceeds limit')
    return int(bound.to_integral_value(rounding=ROUND_CEILING))
