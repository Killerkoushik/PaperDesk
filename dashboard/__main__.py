"""Local, read-only dashboard for the synthetic campaign and optional desk socket."""
import argparse
import hashlib
import secrets
import json
import socket
import sqlite3
import time
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from campaign.history import windows
from campaign.protocol import read
from campaign.rules import Panel
from desk.engine import DAY
from desk.market import PAIRS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUN = ROOT / 'review' / 'synthetic-v33'


def snapshot():
    manifest = read(RUN, 'manifest')
    if not manifest['synthetic']:
        raise ValueError('Only the bundled synthetic campaign can be displayed')
    bars = read(RUN, 'history')
    measurement = read(RUN, 'measurement')
    panel = Panel(bars, manifest['rules'], measurement['costs'])
    refs = read(RUN, 'references')
    power = read(RUN, 'power')
    selection = read(RUN, 'selection')
    start = panel.edges[0]
    rules = []
    for ref in refs:
        rule = ref['rule']
        runs = windows(panel, rule)
        equity = [Decimal(2000)]
        trades = []
        for run in runs:
            base = equity[-1]
            equity.extend(base + v - 2000 for v in run['equity'][1:])
            trades.extend(run['trades'])
        if equity[-1] - 2000 != ref['validation']['net'] or len(trades) != ref['validation']['cycles']:
            raise ValueError('Reconstructed history differs from saved results')
        for t in trades:
            for k in ('entry', 'exit'):
                t[k] = (t[k] - start) // DAY
        rules.append(dict(equity=equity, trades=trades, validation=ref['validation'],
                          power=power['curves'][rule['version']], version=rule['version']))
    markets = {}
    for p in PAIRS:
        markets[p] = [dict(**v, regime=panel.signals[p][v['event']]['regime'])
                      for v in bars[p] if start-120*DAY <= v['event'] <= panel.end]
    return dict(markets=markets, rules=rules, start=start, edges=[(t-start)//DAY for t in panel.edges],
                coverage=measurement['coverage'], horizon=power['horizon'],
                screens=[dict(version=v['version'],reason=v.get('reason',v['status']),
                              status=v['status']) for v in selection['results']],
                winner=selection['winner'])


def status(home):
    try:
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(2)
            client.connect(str(home/'control.sock'))
            client.sendall(b'status')
            with client.makefile() as response:
                report = json.load(response)
        return {k: report[k] for k in ('cursor','total','head','books','mode','active_cash')}
    except (OSError,ValueError,KeyError):
        return None


FIXTURES=ROOT/'review'/'phase-0-2'/'fixture'/'fixtures.json'
FIXTURE_SHA='f3a823268191dceeb0fad47c4ec9820693e640ffef5d44e91eacccaab0d827f4'


def fixture_bytes():
    body=FIXTURES.read_bytes()
    if hashlib.sha256(body).hexdigest()!=FIXTURE_SHA:
        raise ValueError('fixture report drift')
    return body


def page(token=None,observed=False,news=None):
    from campaign import news as intelligence
    try:
        report=intelligence.load(news) if news else intelligence.demo()
    except (OSError,ValueError,sqlite3.Error,TypeError,KeyError):
        report=None
    news_data=json.dumps(report,allow_nan=False,separators=(',',':')).replace('<',r'\u003c')
    template = (HERE/'view.html').read_text()
    data = json.dumps(snapshot(), default=float, separators=(',',':')).replace('<', r'\u003c')
    try:
        fixture=fixture_bytes().decode() if token is None else 'null'
    except (OSError, ValueError):
        fixture='null'
    client='const FIXTURE_TOKEN='+json.dumps(token)+', BUNDLE='+fixture+';\n'
    client+='const NEWS_DATA='+news_data+', STREAM='+json.dumps(bool(observed))+';\n'
    client+='\n'.join((HERE/name).read_text() for name in ('feeds.js','stream.js','news.js','app.js'))
    return template.replace('/*STYLES*/',(HERE/'style.css').read_text()).replace(
        '/*CLIENT*/',client).replace('/*DATA*/',data).encode()


def handler(args,token,html):

    class Handler(BaseHTTPRequestHandler):
        def handle(self):
            try:
                super().handle()
            except (BrokenPipeError, ConnectionResetError):
                # A browser may abandon a pending poll or navigate away.
                self.close_connection = True

        def do_GET(self):
            if self.headers.get('Host') not in (f'127.0.0.1:{args.port}',f'localhost:{args.port}'):
                return self.send_error(403)
            if self.path == '/':
                body, mime = html, 'text/html'
            elif self.path in ('/fixtures','/observed','/status'):
                if not secrets.compare_digest(self.headers.get('X-Desk-Token','').encode(), token.encode()):
                    return self.send_error(403)
                try:
                    mime='application/json'
                    if self.path=='/status':
                        body=json.dumps(status(args.home)).encode()
                    elif self.path=='/observed':
                        if not args.observed:
                            return self.send_error(404)
                        from .stream import snapshot as market_snapshot
                        body=json.dumps(market_snapshot(args.observed,time.time_ns()//1000000),
                                        allow_nan=False).encode()
                    else:
                        body=fixture_bytes()
                except (OSError,ValueError,sqlite3.Error,TypeError,KeyError):
                    return self.send_error(503)
            else:
                return self.send_error(404)
            self.send_response(200)
            self.send_header('Content-Type',mime+'; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src data:; frame-ancestors 'none'")
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self,*args):
            pass

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--home',type=Path,default=ROOT/'.desk')
    parser.add_argument('--export',type=Path)
    parser.add_argument('--observed',type=Path,help='Read synthetic SQLite stream')
    parser.add_argument('--news',type=Path,help='Load a local synthetic news report')
    args = parser.parse_args()
    if args.observed and args.export:
        parser.error('streaming requires a served dashboard')
    token=None if args.export else secrets.token_hex(32)
    html = page(token,args.observed,args.news)
    if args.export:
        args.export.write_bytes(html)
        return

    with ThreadingHTTPServer(('127.0.0.1',args.port),handler(args,token,html)) as server:
        print(f'Paper Desk · http://127.0.0.1:{args.port}',flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()

