"""Exercise a full synthetic campaign without creating a real eligibility record."""
from pathlib import Path
import sys
from . import example
from . import protocol as api
from .__main__ import demo_forward
from .forward import Run


def check(folder):
    api.register(folder,example.history(),example.venue(),example.START)
    measured=api.measure(folder,example.samples())
    if any(b['verdict']!='pass' for b in measured['books'].values()):
        raise RuntimeError('unexpected synthetic affordability failure')
    refs=api.references(folder)
    power=api.power(folder,refs)
    print('Planning floor',power['horizon'],flush=True)
    winner=api.select(folder)
    selection=api.read(folder,'selection')
    print('Screened',len(selection['results']),'Winner',winner,flush=True)
    demo_forward(folder)
    replay=Run(folder/'observation')
    try:
        if any(v['level']!='R1' for v in replay.reports.values()):
            raise RuntimeError('incomplete synthetic observation escaped ceiling')
        print('Verified forward evidence',replay.head)
    finally:
        replay.close()


if __name__=='__main__':
    check(Path(sys.argv[1]))
