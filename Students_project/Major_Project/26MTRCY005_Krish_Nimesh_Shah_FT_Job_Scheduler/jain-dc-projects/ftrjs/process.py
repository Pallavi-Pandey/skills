import sys
from config import DB_PATH, API_HOST, API_PORT, LEADER_LEASE_SECONDS, JOB_LEASE_SECONDS
from .db import Store
from .httpnode import serve_api, serve_scheduler
from .worker import main as worker_main

def main():
    args=sys.argv[1:]; store=Store(DB_PATH)
    if not args: raise SystemExit('usage: python -m ftrjs.process api|scheduler|worker ...')
    if args[0]=='api': serve_api(store,API_HOST,API_PORT)
    elif args[0]=='scheduler':
        _,node,host,port,lease,joblease=args
        serve_scheduler(store,node,host,int(port),float(lease),float(joblease))
    elif args[0]=='worker': worker_main(args[1])
    else: raise SystemExit('unknown process role')
if __name__=='__main__': main()
