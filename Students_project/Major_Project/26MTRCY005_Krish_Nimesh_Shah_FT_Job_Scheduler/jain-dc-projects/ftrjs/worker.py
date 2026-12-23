import json, time, urllib.request, urllib.error, os, threading
from config import SCHEDULERS, HEARTBEAT_SECONDS, JOB_LEASE_SECONDS, CHECKPOINT_EVERY, POLL_SECONDS

def request(url, payload=None, timeout=2):
    data=None if payload is None else json.dumps(payload).encode()
    req=urllib.request.Request(url,data=data,headers={"Content-Type":"application/json"} if data else {})
    with urllib.request.urlopen(req,timeout=timeout) as r: return json.loads(r.read() or b'{}')

class Worker:
    def __init__(self,worker_id):
        self.worker_id=worker_id; self.completed=0; self.running=True; self.host='127.0.0.1'; self.pid=os.getpid()
    def leader_url(self):
        for node,(host,port) in SCHEDULERS.items():
            try:
                role=request(f"http://{host}:{port}/role",timeout=0.5)
                if role.get('is_leader') and role.get('lease_until',0)>time.time(): return f"http://{host}:{port}",role['epoch']
            except Exception: pass
        return None,None
    def heartbeat(self):
        while self.running:
            base,epoch=self.leader_url()
            if base:
                try: request(base+'/internal/heartbeat',{"worker_id":self.worker_id,"host":self.host,"port":0,"pid":self.pid,"completed_jobs":self.completed})
                except Exception: pass
            time.sleep(HEARTBEAT_SECONDS)
    def execute(self,base,job,epoch):
        cursor=int(job['checkpoint']); total=int(job['checkpoint_sum']); end=int(job['end']); start=int(job['start'])
        next_checkpoint=cursor+CHECKPOINT_EVERY
        for n in range(max(start,cursor+1),end+1):
            total+=n; cursor=n
            if cursor>=next_checkpoint:
                try: request(base+'/internal/checkpoint',{"job_id":job['job_id'],"worker_id":self.worker_id,"epoch":epoch,"cursor":cursor,"total":total})
                except Exception: return
                next_checkpoint=cursor+CHECKPOINT_EVERY
        try:
            result=request(base+'/internal/complete',{"job_id":job['job_id'],"worker_id":self.worker_id,"epoch":epoch,"result":total})
            if result.get('ok') and result.get('message') in ('COMMITTED','DUPLICATE_IGNORED'): self.completed+=1
        except Exception: pass
    def run(self):
        threading.Thread(target=self.heartbeat,daemon=True).start()
        print(f"[{self.worker_id}] started pid={self.pid}",flush=True)
        while self.running:
            base,epoch=self.leader_url()
            if base:
                try:
                    data=request(base+'/internal/claim',{"worker_id":self.worker_id})
                    job=data.get('job')
                    if job: self.execute(base,job,epoch); continue
                except Exception: pass
            time.sleep(POLL_SECONDS)

def main(worker_id): Worker(worker_id).run()
