"""Separate dispatcher. Defaults to an offline receiver with no network path."""
import argparse
import fcntl
import http.client
import json
import os
from pathlib import Path
import re
import time
from urllib.parse import urlsplit

from .health import Health,CODES


def checked(kind,body):
    # Restrict the wire format even if a local queue row has been altered.
    if kind=='heartbeat':
        if (set(body)=={'ok','counter'} and body['ok'] is True and
                type(body['counter']) is int and body['counter']>0):
            return body
    if kind=='alert' and set(body)=={'code','level','state','at_ms'}:
        if (body['code'] in CODES and body['level'] in ('info','warning','critical')
                and body['state'] in ('open','resolved') and type(body['at_ms']) is int):
            return body
    raise ValueError('invalid notification')


def local(folder):
    """Idempotent receiver for drills. Receipt is not phone delivery."""
    folder.mkdir(mode=0o700,exist_ok=True,parents=True)
    def receive(kind,body,idx):
        data=json.dumps(checked(kind,body),sort_keys=True)
        path=folder/f'{idx:012d}-{kind}.json'
        try:
            with path.open('x') as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
        except FileExistsError:
            return path.read_text()==data
        return True
    return receive


def gateway(config):
    """Only operator-provided, fixed HTTPS URLs. No redirects, credentials or response logging."""
    targets={}
    for kind in ('alert','heartbeat'):
        url=urlsplit(config[kind])
        if (url.scheme!='https' or not url.hostname or url.username is not None
                or url.port not in (443,None) or url.query or url.fragment
                or not re.fullmatch(r'[a-zA-Z0-9.-]+',url.hostname)
                or not re.fullmatch(r'/[a-zA-Z0-9_./-]*',url.path)):
            raise ValueError('invalid notification destination')
        targets[kind]=url
    def send(kind,body,idx):
        payload=json.dumps(checked(kind,body),sort_keys=True).encode()
        url=targets[kind]
        conn=http.client.HTTPSConnection(url.hostname,timeout=4)
        try:
            conn.request('POST',url.path,body=payload,headers={
                'Content-Type':'application/json','Idempotency-Key':str(idx)})
            return 200<=conn.getresponse().status<300
        except http.client.HTTPException:
            return False
        finally:
            conn.close()
    return send


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root',type=Path)
    parser.add_argument('--gateway',type=Path)
    parser.add_argument('--allow-external',action='store_true')
    parser.add_argument('--once',action='store_true')
    args=parser.parse_args()
    if bool(args.gateway)!=args.allow_external:
        parser.error('external dispatch requires both --gateway FILE and --allow-external')
    os.umask(0o077)
    if args.gateway:
        st=args.gateway.lstat()
        if (args.gateway.is_symlink() or not args.gateway.is_file() or
                st.st_uid not in (0,os.getuid()) or st.st_mode&0o077):
            parser.error('gateway config must be a private operator file')
        send=gateway(json.loads(args.gateway.read_text()))
    else:
        send=local(args.root/'receipts')
    with Health(args.root) as health, (args.root/'dispatch.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        while True:
            now=time.time_ns()//1000000
            health.monitor(now)
            health.deliver(send,now)
            if args.once:
                break
            time.sleep(5)


if __name__=='__main__':
    main()
