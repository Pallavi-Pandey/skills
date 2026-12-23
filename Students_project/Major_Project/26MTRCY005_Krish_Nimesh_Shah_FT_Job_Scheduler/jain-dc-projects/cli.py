import argparse, json, urllib.request
from config import API_HOST, API_PORT
BASE=f'http://{API_HOST}:{API_PORT}'
def call(path,data=None):
    body=None if data is None else json.dumps(data).encode()
    req=urllib.request.Request(BASE+path,data=body,headers={'Content-Type':'application/json'} if body else {})
    with urllib.request.urlopen(req,timeout=4) as r:return json.loads(r.read())
def main():
    p=argparse.ArgumentParser(description='FTRJS command line'); sub=p.add_subparsers(dest='cmd',required=True)
    s=sub.add_parser('submit');s.add_argument('--start',type=int,required=True);s.add_argument('--end',type=int,required=True);s.add_argument('--job-id')
    sub.add_parser('jobs');sub.add_parser('workers');sub.add_parser('status')
    a=p.parse_args()
    if a.cmd=='submit': print(json.dumps(call('/api/jobs',{'start':a.start,'end':a.end,'job_id':a.job_id}),indent=2))
    else:
        snap=call('/api/snapshot')
        if a.cmd=='status': print(json.dumps({k:snap[k] for k in ('leader','epoch','lease_until')},indent=2))
        elif a.cmd=='jobs': print(json.dumps(snap['jobs'],indent=2))
        else: print(json.dumps(snap['workers'],indent=2))
if __name__=='__main__': main()
