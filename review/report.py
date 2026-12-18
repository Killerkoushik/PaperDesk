"""Run with python3 -m review.report review/synthetic-v33"""
from collections import Counter
from pathlib import Path
import sys
from campaign.protocol import read
from campaign.forward import Run


def report(root):
    registration=read(root,'manifest')
    if not registration['synthetic']:
        raise ValueError('private campaigns must remain local')
    measurement=read(root,'measurement')
    references=read(root,'references')
    power=read(root,'power')
    selection=read(root,'selection')
    print('# Synthetic campaign verification')
    print('\nThis is a software exercise on generated prices. It carries no market evidence.')
    print('\n## Affordability')
    print('\nThe synthetic schedule includes 30 days and 1,440 one-minute slots per pair per day.')
    for k in ('2000','1000'):
        book=measurement['books'][k]
        print(f"\n- ₹{k} simulation — {book['verdict']}. Both legs cleared on {len(book['pairs'])} pairs under base and repriced costs.")
    print('\n## Walk-forward results')
    print('\n| Rule | Cycles | Net ₹ | Mean gross R | Mean net R | Break-even R |')
    print('|---|---:|---:|---:|---:|---:|')
    for ref in references:
        name=ref['rule']['clauses'][0][0].title()
        r=ref['validation']
        print(f"| {name} | {r['cycles']} | {r['net']:.2f} | {r['gross_r']:.3f} | {r['net_r']:.3f} | {r['breakeven']:.3f} |")
    print('\n## Planning power')
    print('\nThe simulator shifts returns to a hypothetical effect. Passing this test does not mean that a strategy achieved that effect.')
    print('\n| Rule | Days | Expected cycles | 14-day joint | 7-day joint | 28-day joint | Passed |')
    print('|---|---:|---:|---:|---:|---:|---|')
    for ref in references:
        name=ref['rule']['clauses'][0][0].title()
        for v in power['curves'][ref['rule']['version']]:
            rates=' | '.join(f"{x['joint']:.2%}" for x in v['checks'])
            print(f"| {name} | {v['horizon']} | {v['expected']:.2f} | {rates} | {v['passed']} |")
    print(f"\nThe planning floor was {power['horizon']} days.")
    print('\n## Selection')
    print(f"\nThe frozen manifest contained {len(selection['results'])} candidates. The divisor remained 200.\n")
    for reason,count in Counter(r.get('reason',r['status']) for r in selection['results']).items():
        print(f'- {count} stopped at {reason}.')
    print('\nCampaign closed without a finalist.' if selection['closed'] else '\nA finalist requires fresh validation.')
    replay=Run(root/'observation')
    try:
        print('\n## Forward refusal check')
        print(f"\nThe separate incomplete observation replayed as **{replay.reports['primary']['level']}**. Missing dates cannot be replaced with historical prices.")
        print(f'\nVerified ledger head `{replay.head}`.')
    finally:
        replay.close()
    print('\nFull calibration and operational approval remain outstanding. No deployment was authorized.')


if __name__=='__main__':
    report(Path(sys.argv[1]))
