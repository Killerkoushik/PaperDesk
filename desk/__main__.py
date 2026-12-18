"""A local, single-threaded Unix socket service and its typed client."""
import argparse
import getpass
import time
import json
import os
from pathlib import Path
import select
import socket
import struct
import sys
import tempfile
from .ledger import Ledger, initialize, restore
from .market import Refused

COMMANDS = ('status','evidence','research','replay','pause','resume')


def pretty(value):
    return json.dumps(value,indent=2,default=str,ensure_ascii=False)


def dispatch(ledger, cmd):
    if cmd == 'status':
        return ledger.report()
    if cmd == 'evidence':
        return ledger.evidence()
    if cmd == 'replay':
        _, head, count = ledger.verify()
        return dict(verified=count,head=head)
    if cmd == 'resume':
        return dict(denied='Only the service operator can type RESUME on the service console.')
    if cmd in ('pause','research'):
        return ledger.commit(cmd)
    return dict(denied='unknown command')


def serve(ledger, play=False):
    path = ledger.home/'control.sock'
    if path.is_socket():
        path.unlink()
    with socket.socket(socket.AF_UNIX) as server:
        server.bind(str(path))
        server.listen(8)
        readers = [server]
        if sys.stdin.isatty():
            readers.append(sys.stdin)
        print('Offline fixture ready. Console commands: NEXT, RESUME, SNAPSHOT, QUIT',flush=True)
        deadline = time.monotonic()+1
        while True:
            playing = play and ledger.state['cursor'] < len(ledger.stream)
            wait = max(0,deadline-time.monotonic()) if playing else None
            for ready in select.select(readers,[],[],wait)[0]:
                if ready == server:
                    conn,_ = server.accept()
                    with conn:
                        conn.settimeout(1)
                        _,uid,_ = struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
                        if uid != os.getuid():
                            continue
                        try:
                            cmd = conn.recv(64).decode('ascii').strip()
                            conn.sendall(pretty(dispatch(ledger,cmd)).encode())
                        except (ConnectionError,TimeoutError,UnicodeError):
                            continue
                else:
                    line = sys.stdin.readline()
                    if not line or line.strip()=='QUIT':
                        return
                    cmd = line.strip()
                    if cmd=='NEXT' and ledger.state['cursor'] < len(ledger.stream):
                        print(ledger.commit('next'))
                    elif cmd=='RESUME':
                        if not ledger.authorize(getpass.getpass('Operator passphrase: ')):
                            print('Denied')
                            continue
                        ledger.verify()
                        try:
                            print(ledger.commit('resume'))
                        except Refused as error:
                            print('Denied',error)
                    elif cmd=='SNAPSHOT':
                        ledger.snapshot()
                        print('Verified snapshot saved')
            if playing and time.monotonic() >= deadline and ledger.state['cursor']<len(ledger.stream):
                print(ledger.commit('next'),flush=True)
                deadline = time.monotonic()+1
                if ledger.state['cursor']==len(ledger.stream):
                    ledger.snapshot()


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description='Paper desk v3.3 • synthetic fixtures only')
    parser.add_argument('--home',type=Path,default=Path('.desk'))
    parser.add_argument('--play',action='store_true',help='advance fixtures automatically while serving')
    parser.add_argument('--to',type=Path,help='new directory for offline restore')
    parser.add_argument('command',choices=('demo','init','serve','restore',*COMMANDS))
    args = parser.parse_args()
    home = args.home.resolve()
    cmd = args.command
    if cmd=='init':
        password = None
        if sys.stdin.isatty():
            password = getpass.getpass('Set local resume passphrase (blank disables resume): ')
            if password and (len(password)<12 or password != getpass.getpass('Repeat: ')):
                parser.error('Use matching passphrases of at least 12 characters')
        initialize(home,password)
        print('Initialized', home)
    elif cmd=='restore':
        if not args.to:
            parser.error('restore requires --to NEW_DIRECTORY')
        print(pretty(restore(home,args.to.resolve())))
    elif cmd=='demo':
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)/'run'
            initialize(root)
            ledger = Ledger(root)
            try:
                for e in ledger.stream:
                    print(e['kind'], ledger.commit('next')['2000'])
                ledger.snapshot()
                print(pretty(ledger.report()))
            finally:
                ledger.close()
    elif cmd=='serve':
        ledger = Ledger(home)
        try:
            serve(ledger,args.play)
        finally:
            ledger.close()
    else:
        with socket.socket(socket.AF_UNIX) as client:
            client.connect(str(home/'control.sock'))
            client.sendall(cmd.encode())
            with client.makefile() as output:
                print(output.read())


if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        pass
    except Exception as exc:
        sys.exit(f'Desk unavailable (fail closed): {exc}')
