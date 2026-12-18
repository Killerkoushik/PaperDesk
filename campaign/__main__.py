"""All commands are local. Only capture has a public market transport."""
import argparse
import os
from pathlib import Path
import time
from . import protocol as api
from . import example
from .capture import daily_history,capture,measured,parse
from .forward import Run,freeze
from .validation import validate,roles,trusted
from .calibration import run as calibrate
from .monitor import watch
from desk.market import D,PAIRS
from desk.fixtures import encode,decode,digest
from desk.engine import DAY


def demo_forward(folder):
    m,history=api.inputs(folder)
    if not m['synthetic']:
        raise ValueError('synthetic campaign required')
    start=history[PAIRS[0]][-1]['event']
    path=folder/'observation'
    freeze(path,m['candidates'][0],start,365,m['seed'],D(0),D(0),
           {p:history[p][-220:] for p in PAIRS},example.bands()['base'])
    run=Run(path)
    try:
        run.append(dict(now=start,inputs=[]))
        run.append(dict(now=start+365*DAY-32000,inputs=[]))
        run.append(dict(now=start+365*DAY,inputs=[]))
        print(encode(run.reports))
    finally:
        run.close()


def main():
    os.umask(0o077)
    parser=argparse.ArgumentParser(description='Paper desk research and validation')
    parser.add_argument('command',choices=['demo','power','select','summary','calibrate',
         'capture','seal','verify','register','measure','decide','validate','freeze','watch','audit','forward-demo'])
    parser.add_argument('folder',type=Path)
    for key in ('policy','archive','input','run'):
        parser.add_argument('--'+key,type=Path)
    parser.add_argument('--once',action='store_true')
    parser.add_argument('--action',choices=['proceed','stop','switch','observe'])
    parser.add_argument('--start',type=int,help='UTC Unix milliseconds')
    args=parser.parse_args()
    folder=args.folder.resolve()
    cmd=args.command
    def required(*keys):
        for key in keys:
            if not getattr(args,key):
                parser.error('missing --'+key)
    if cmd=='demo':
        api.register(folder,example.history(),example.venue(),example.START)
        result=api.measure(folder,example.samples())
        print('Synthetic affordability',[(k,v['verdict']) for k,v in result['books'].items()])
        for item in api.references(folder):
            print(item['rule']['clauses'],item['validation']['cycles'],'validation cycles')
    elif cmd=='forward-demo':
        demo_forward(folder)
    elif cmd=='capture':
        required('policy')
        cfg=roles('collector')
        capture(folder,trusted(args.policy,cfg['operator']),args.once)
    elif cmd in ('seal','verify'):
        from .archive import seal,verify
        cfg=roles('operator')
        print(encode((seal if cmd=='seal' else verify)(folder,Path(cfg['archive_seal']))))
    elif cmd=='register':
        required('input','policy','start')
        cfg=roles('operator')
        if args.start<=time.time_ns()//1000000:
            raise ValueError('measurement interval must be prospective')
        data=decode(args.input.read_text())
        policy=trusted(args.policy,cfg['operator'])
        api.register(folder,data['bars'],data['rules'],args.start,synthetic=False,
            rights=digest(encode(policy)),exchangeable=data['exchangeable'],
            setup=D(data['setup']),daily=D(data['daily']),custom=data.get('custom',[]))
        from desk.fixtures import immutable
        immutable(Path(cfg['registration']),encode(dict(manifest=digest(encode(api.read(folder,'manifest'))))))
    elif cmd=='measure':
        required('archive','policy')
        m,_=api.inputs(folder)
        policy=decode(args.policy.read_text())
        if digest(encode(policy))!=m['rights'] or time.time_ns()//1000000<m['start']+30*DAY:
            raise ValueError('unverified policy or incomplete interval')
        cfg=roles('research')
        anchor=trusted(Path(cfg['archive_seal']),cfg['operator'])
        report=api.measure(folder,measured(args.archive,policy,m['start'],anchor),
                           daily_history(args.archive,policy,anchor))
        print(report['books']['2000']['verdict'])
        if report['books']['2000']['verdict']=='pass':
            api.references(folder)
    elif cmd=='power':
        print('Horizon',api.power(folder,api.read(folder,'references'))['horizon'])
    elif cmd=='decide':
        required('action')
        roles('operator')
        if args.action=='proceed':
            required('start')
            if not api.read(folder,'power')['horizon']:
                raise ValueError('no qualifying horizon')
        if args.action=='observe' and input('Enter "I accept R1" to acknowledge the ceiling: ')!='I accept R1':
            raise PermissionError('R1 acknowledgement required')
        api.write(folder,'decision',dict(action=args.action,manifest=digest(encode(api.read(folder,'manifest'))),
                  start=args.start,ceiling=args.action=='observe'))
    elif cmd=='select':
        print('Winner',api.select(folder))
    elif cmd=='calibrate':
        m,panel=api.recover_panel(folder)
        result=calibrate(folder,m,panel.costs)
        api.write(folder,'calibration',result)
        print('Calibration passed',result['passed'])
    elif cmd=='validate':
        required('archive','policy','start')
        validate(folder,args.archive,args.policy,args.start)
    elif cmd=='freeze':
        cfg=roles('execution')
        m,bars=api.inputs(folder)
        record=trusted(Path(cfg['record']),cfg['validator'])
        candidate=next(v for v in m['candidates'] if v['version']==record['version'])
        freeze(Path(cfg['run']),candidate,record['start'],record['horizon'],m['seed'],
               m['setup'],m['daily'],{p:bars[p][-220:] for p in PAIRS},
               api.read(folder,'measurement')['costs']['base'],synthetic=False,ceiling=False,
               authorization=Path(cfg['record']))
    elif cmd=='watch':
        required('archive','policy')
        cfg=roles('execution')
        if folder!=Path(cfg['run']).resolve():
            raise PermissionError('unregistered observation')
        print(encode(watch(folder,args.archive,trusted(args.policy,cfg['operator']))))
    elif cmd=='audit':
        run=Run(folder)
        try:
            print(encode(dict(events=run.index,head=run.head,terminal=run.reports,missing=run.failures)))
        finally:
            run.close()
    else:
        for name in ('manifest','measurement','references','power','decision','selection','final_power'):
            print(name,'present' if (folder/(name+'.json')).exists() else 'absent')


if __name__=='__main__':
    main()
