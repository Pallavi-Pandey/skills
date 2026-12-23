import subprocess, sys, time, os, signal
from pathlib import Path
from config import ROOT, DATA_DIR, LOG_DIR, DB_PATH, API_HOST, API_PORT, SCHEDULERS, WORKER_COUNT, LEADER_LEASE_SECONDS, JOB_LEASE_SECONDS

procs=[]
def start(name,args,logfile):
    f=open(LOG_DIR/logfile,'w',encoding='utf-8')
    p=subprocess.Popen([sys.executable,*args],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,creationflags=getattr(subprocess,'CREATE_NEW_PROCESS_GROUP',0))
    procs.append((name,p,f)); print(f"Started {name}: PID {p.pid}")

if __name__=='__main__':
    DATA_DIR.mkdir(exist_ok=True); LOG_DIR.mkdir(exist_ok=True)
    print('FTRJS 2.0 — standard-library deployment')
    start('api',['-m','ftrjs.process','api'], 'api.log')
    for node,(host,port) in SCHEDULERS.items():
        start(node,['-m','ftrjs.process','scheduler',node,host,str(port),str(LEADER_LEASE_SECONDS),str(JOB_LEASE_SECONDS)],f'{node}.log')
    time.sleep(0.8)
    for i in range(1,WORKER_COUNT+1): start(f'worker-{i}',['-m','ftrjs.process','worker',f'worker-{i}'],f'worker-{i}.log')
    with open(DATA_DIR/'processes.json','w') as f:
        import json; json.dump([{"name":n,"pid":p.pid} for n,p,_ in procs],f,indent=2)
    print(f"Dashboard: http://{API_HOST}:{API_PORT}")
    print('Press Ctrl+C to stop all FTRJS processes.')
    try:
        while True:
            dead=[(n,p) for n,p,_ in procs if p.poll() is not None]
            for n,p in dead: print(f'WARNING: {n} exited with code {p.returncode}')
            time.sleep(2)
    except KeyboardInterrupt: pass
    finally:
        for n,p,f in reversed(procs):
            if p.poll() is None: p.terminate()
            f.close()
