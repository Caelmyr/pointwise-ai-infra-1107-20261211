"""Terminal commands and local HTTP service for FiberBath."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from .desk.contracts import operations
from .desk.service import Workbench
from .diagnostics import benchmark,demo,fuzz
from .journal.contracts import Conflict,Corrupt
from .scenario import run_scenario
from .wire.client import Station,station_check
from .wire.http import document,listening
from .wire.routes import endpoints


def arguments():
    parser=argparse.ArgumentParser(prog='fiberbath')
    parser.add_argument('--journal',default='state/conditioning.sqlite3')
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('register').add_argument('filename')
    for method,action,named in operations():
        leaf=sub.add_parser(action)
        leaf.add_argument('lot')
        if named:
            leaf.add_argument('key')
        if method=='POST':
            leaf.add_argument('filename')
    for action in ('routes','lots','demo','scenario'):
        sub.add_parser(action)
    sub.add_parser('check-station').add_argument('station')
    relay=sub.add_parser('relay')
    relay.add_argument('station')
    relay.add_argument('method',choices=('GET','POST'))
    relay.add_argument('endpoint')
    relay.add_argument('filename',nargs='?')
    server=sub.add_parser('serve')
    server.add_argument('--bind',default='127.0.0.1')
    server.add_argument('--port',type=int,default=22622)
    sub.add_parser('bench').add_argument('--rows',type=int,default=14000)
    random=sub.add_parser('fuzz')
    random.add_argument('--seed',type=int,default=210)
    random.add_argument('--trials',type=int,default=120)
    return parser.parse_args()


def execute(args):
    action=args.action
    if action=='routes':
        return endpoints()
    if action=='demo':
        with TemporaryDirectory(prefix='fiberbath-') as root:
            return demo(Workbench(Path(root)/'desk.sqlite3'))
    if action=='scenario':
        return run_scenario()
    if action=='bench':
        return benchmark(args.rows)
    if action=='fuzz':
        return fuzz(args.seed,args.trials)
    filename=getattr(args,'filename',None)
    data=None
    if filename is not None:
        data=document(sys.stdin.buffer.read() if filename=='-' else Path(filename).read_bytes())
    if action=='check-station':
        return station_check(Station(args.station))
    if action=='relay':
        return Station(args.station).relay(args.method,args.endpoint,data)
    desk=Workbench(args.journal)
    if action=='serve':
        with listening(desk,args.bind,args.port) as server:
            print(json.dumps({'port':server.server_port}),flush=True)
            server.serve_forever()
        return None
    if action=='lots':
        return desk.list()
    if action=='register':
        return desk.register(data)
    return desk.call(action,args.lot,getattr(args,'key',None),data)


def main():
    try:
        reply=execute(arguments())
    except Conflict as error:
        print(json.dumps({'error':str(error)}),file=sys.stderr)
        return 3
    except (Corrupt,KeyError,OSError,TypeError,ValueError) as error:
        print(json.dumps({'error':str(error)}),file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 0
    if isinstance(reply,str):
        sys.stdout.write(reply)
    elif reply is not None:
        print(json.dumps(reply,ensure_ascii=False,sort_keys=True))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
