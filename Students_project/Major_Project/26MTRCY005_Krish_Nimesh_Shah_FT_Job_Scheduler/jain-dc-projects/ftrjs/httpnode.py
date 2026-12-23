import json, threading, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from .dashboard import PAGE

class NodeHandler(BaseHTTPRequestHandler):
    store=None; node_id=None; lease_seconds=5; job_lease=6
    def log_message(self,*args): pass
    def _send(self, code, obj, content_type="application/json"):
        body=obj.encode() if isinstance(obj,str) else json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type",content_type); self.send_header("Content-Length",str(len(body))); self.send_header("Access-Control-Allow-Origin","*"); self.end_headers(); self.wfile.write(body)
    def _body(self):
        n=int(self.headers.get('Content-Length','0')); return json.loads(self.rfile.read(n) or b'{}')
    def do_OPTIONS(self): self._send(204,{})
    def do_GET(self):
        path=urlparse(self.path).path
        if path=='/': return self._send(200,PAGE,"text/html; charset=utf-8")
        if path in ('/api/snapshot','/api/status'):
            return self._send(200,self.store.snapshot())
        if path=='/role':
            leader,epoch,until=self.store.current_leader(); return self._send(200,{"leader":leader,"epoch":epoch,"is_leader":leader==self.node_id,"lease_until":until})
        self._send(404,{"error":"not found"})
    def do_POST(self):
        path=urlparse(self.path).path
        try: data=self._body()
        except Exception: return self._send(400,{"error":"invalid JSON"})
        if path=='/api/jobs':
            try:
                start=int(data['start']); end=int(data['end']); jid=str(data.get('job_id') or f"job-{int(time.time()*1000)}")
                if end<start or end-start>100_000_000: raise ValueError()
                self.store.create_job(start,end,jid); return self._send(201,{"job_id":jid,"state":"PENDING"})
            except Exception: return self._send(400,{"error":"provide integer start/end with end >= start; range max 100,000,000"})
        if path=='/internal/heartbeat':
            self.store.heartbeat(data['worker_id'],data.get('host','127.0.0.1'),int(data.get('port',0)),int(data.get('pid',0)),int(data.get('completed_jobs',0)))
            return self._send(200,{"ok":True})
        if path=='/internal/claim':
            leader,epoch,until=self.store.current_leader()
            if leader!=self.node_id or until<time.time(): return self._send(409,{"error":"NOT_LEADER","leader":leader,"epoch":epoch})
            job=self.store.claim_job(data['worker_id'],epoch,self.job_lease)
            if job: job['epoch']=epoch
            return self._send(200,{"job":job,"epoch":epoch})
        if path=='/internal/checkpoint':
            ok=self.store.checkpoint(data['job_id'],data['worker_id'],int(data['epoch']),int(data['cursor']),int(data['total']))
            return self._send(200,{"ok":ok})
        if path=='/internal/complete':
            ok,msg=self.store.complete(data['job_id'],data['worker_id'],int(data['epoch']),int(data['result']))
            return self._send(200 if ok else 409,{"ok":ok,"message":msg})
        self._send(404,{"error":"not found"})

class SchedulerLoop:
    def __init__(self,store,node_id,lease_seconds): self.store=store; self.node_id=node_id; self.lease=lease_seconds
    def run(self,stop):
        while not stop.is_set():
            leader,epoch=self.store.leadership(self.node_id,self.lease)
            if leader:
                # Expire workers for observability; job leases are reclaimed by claim_job.
                now=time.time()
                with self.store.connect() as c:
                    c.execute("UPDATE workers SET status='DEAD' WHERE status='ALIVE' AND last_seen<?",(now-4,))
            stop.wait(1.0)

def serve_scheduler(store,node_id,host,port,lease_seconds,job_lease):
    handler=type(f"Handler_{node_id}",(NodeHandler,),{"store":store,"node_id":node_id,"lease_seconds":lease_seconds,"job_lease":job_lease})
    server=ThreadingHTTPServer((host,port),handler); stop=threading.Event()
    threading.Thread(target=SchedulerLoop(store,node_id,lease_seconds).run,args=(stop,),daemon=True).start()
    print(f"[{node_id}] HTTP scheduler listening on {host}:{port}",flush=True)
    try: server.serve_forever()
    finally: stop.set(); server.server_close()

def serve_api(store,host,port):
    handler=type("APIHandler",(NodeHandler,),{"store":store,"node_id":"api"})
    server=ThreadingHTTPServer((host,port),handler)
    print(f"[api] Dashboard: http://{host}:{port}",flush=True)
    try: server.serve_forever()
    finally: server.server_close()
