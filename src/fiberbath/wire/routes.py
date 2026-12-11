"""Resolve request paths and delegate to the laboratory workbench."""
from urllib.parse import unquote,urlsplit

from fiberbath.desk.contracts import ITEM_POST,ITEM_READ,SHELF_POST,SHELF_READ,WRITES,operations
from fiberbath.journal.contracts import Conflict,Corrupt

from .contracts import Reply


def endpoints():
    listed=['GET /healthz','GET /routes','GET /lots','POST /lots']
    for method,verb,named in operations():
        listed.append(f'{method} /lots/<lot>/{verb}' + ('/<key>' if named else ''))
    return listed


def _service(request,method,parts,body):
    if parts==['healthz'] and method=='GET':
        return readiness(request)
    if parts==['routes'] and method=='GET':
        return Reply(200,{'routes':endpoints()})
    if parts==['lots']:
        return Reply(201,request.register(body)) if method=='POST' else Reply(200,request.list())
    if parts[0]=='lots' and len(parts) in (3,4):
        lot,action,*names=parts[1:]
        key=names[0] if names else None
        reads,writes=(ITEM_READ,ITEM_POST) if names else (SHELF_READ,SHELF_POST)
        if action in reads|writes:
            expected='GET' if action in reads else 'POST'
            if method!=expected:
                return Reply(405,{'error':'method differs from operation'})
            result=request.call(action,lot,key,body)
            if action.endswith('.csv'):
                return Reply(200,result,'text/csv; charset=utf-8')
            if action.endswith('.txt'):
                return Reply(200,result,'text/plain; charset=utf-8')
            return Reply(201 if action in WRITES else 200,result)
    return Reply(404,{'error':'no operation for that path'})


def dispatch(workbench,method,uri,body=None):
    try:
        parsed=urlsplit(uri)
        if parsed.query or parsed.fragment:
            raise ValueError('operation parameters are sent in the body')
        parts=[unquote(component) for component in parsed.path.strip('/').split('/')]
        return _service(workbench,method,parts,body)
    except Conflict as error:
        return Reply(409,{'error':str(error)})
    except KeyError as error:
        return Reply(404,{'error':str(error.args[0])})
    except Corrupt as error:
        return Reply(503,{'error':str(error)})
    except (TypeError,ValueError) as error:
        return Reply(400,{'error':str(error)})


def readiness(workbench):
    """Check that the station can read its journal as well as bind a port."""
    summary=workbench.list()
    count=len(summary['lots'])
    return Reply(200,{'ready':True,'registered_lots':count,'protocol':1})
