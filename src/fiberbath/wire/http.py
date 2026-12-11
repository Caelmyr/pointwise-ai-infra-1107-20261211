"""Standard-library HTTP bridge for a controlled local laboratory network."""
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json

from .contracts import JSON_TYPE,MAX_BODY,Reply
from .routes import dispatch


def _reject(raw):
    raise ValueError(f'{raw} is not a finite JSON number')


def _once(pairs):
    body={}
    for name,value in pairs:
        if name in body:
            raise ValueError('JSON members must be distinct')
        body[name]=value
    return body


def document(raw):
    try:
        return json.loads(raw,parse_constant=_reject,object_pairs_hook=_once)
    except (UnicodeError,ValueError,RecursionError) as error:
        raise ValueError('invalid JSON document') from error


def payload_from(stream,header):
    length=int(header)
    if not 0<length<=MAX_BODY:
        return Reply(413,{'error':'request is outside the device envelope'})
    content=stream.read(length)
    if len(content)!=length:
        raise ValueError('received body differs from declared size')
    return document(content)


class Handler(BaseHTTPRequestHandler):
    def write_reply(self,reply):
        data=(json.dumps(reply.body,ensure_ascii=False,allow_nan=False) if reply.mime==JSON_TYPE else reply.body)
        encoded=data.encode()
        self.send_response(reply.status)
        self.send_header('Content-Type',reply.mime)
        self.send_header('Content-Length',str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)

    def do_GET(self):
        self.write_reply(dispatch(self.server.desk,'GET',self.path))

    def do_POST(self):
        try:
            body=payload_from(self.rfile,self.headers.get('Content-Length','0'))
        except ValueError as error:
            self.write_reply(Reply(400,{'error':str(error)}))
            return
        self.write_reply(body if isinstance(body,Reply) else dispatch(self.server.desk,'POST',self.path,body))

    def log_message(self,*_):
        return


def listening(desk,address,port):
    listener=ThreadingHTTPServer((address,port),Handler)
    listener.desk=desk
    return listener
