"""Terminal relay for checking the local station over the same HTTP transport."""
from dataclasses import dataclass
import json
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, Request, build_opener


@dataclass(frozen=True)
class Station:
    address: str

    def origin(self):
        parts=urlsplit(self.address)
        if parts.scheme!='http' or parts.hostname not in {'127.0.0.1','localhost','::1'}:
            raise ValueError('relay requires an HTTP loopback station')
        if parts.path not in ('','/') or parts.username or parts.password or parts.query or parts.fragment:
            raise ValueError('station requires a plain HTTP origin')
        if parts.port is None:
            raise ValueError('station must include its port')
        return self.address.rstrip('/')

    def relay(self,method,path,body):
        target=urlsplit(path)
        if target.scheme or target.netloc or not path.startswith('/') or path.startswith('//'):
            raise ValueError('relay requires an absolute endpoint path')
        if method=='GET' and body is not None:
            raise ValueError('GET relay takes no document')
        data=None if body is None else json.dumps(body,ensure_ascii=False,allow_nan=False).encode()
        request=Request(self.origin()+path,method=method,data=data,headers={'Content-Type':'application/json'})
        opener=build_opener(ProxyHandler({}))
        try:
            response=opener.open(request,timeout=3)
        except HTTPError as error:
            response=error
        with response:
            mime=response.headers.get_content_type()
            result=response.read()
            if mime=='application/json':
                result=json.loads(result)
            else:
                result=result.decode(response.headers.get_content_charset('utf-8'))
            return {'status':response.status,'content_type':mime,'body':result}


def station_check(station):
    readiness=station.relay('GET','/healthz',None)
    if readiness['status']!=200:
        raise ValueError('station did not return a ready journal')
    inventory=station.relay('GET','/routes',None)
    if inventory['status']!=200 or not isinstance(inventory['body'],dict):
        raise ValueError('station did not advertise its operations')
    entries=inventory['body'].get('routes')
    if not isinstance(entries,list) or 'POST /lots' not in entries:
        raise ValueError('station is missing lot intake')
    return {'station':station.origin(),'health':readiness['body'],'routes':len(entries)}
