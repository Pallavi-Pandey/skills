"""Run real HTTPS integration tests against an isolated disposable instance.

Usage: python tests/run_demo.py [--evidence evidence] [--screenshots]
Never points at the real project's data directory. Screenshots require Playwright
and a Chromium browser (optional). All passwords and files are synthetic.
"""
import argparse
import contextlib
import html
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time

import requests

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from database import connect, initialize
from security import issue_token, load_keys


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class TLSRelay:
    """Record actual encrypted TCP payload bytes while forwarding TLS unmodified."""
    def __init__(self, port):
        self.listener = socket.socket()
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(1)
        self.listener.settimeout(10)
        self.port = self.listener.getsockname()[1]
        self.server_port = port
        self.buffers = [bytearray(), bytearray()]
        self.thread = threading.Thread(target=self.run, daemon=True)
        self.thread.start()

    def run(self):
        try:
            with self.listener, self.listener.accept()[0] as downstream, socket.create_connection(("127.0.0.1", self.server_port)) as upstream:
                def pump(source, destination, index):
                    try:
                        while chunk := source.recv(65536):
                            self.buffers[index].extend(chunk)
                            destination.sendall(chunk)
                    except OSError:
                        pass
                    finally:
                        with contextlib.suppress(OSError):
                            destination.shutdown(socket.SHUT_WR)
                a=threading.Thread(target=pump,args=(downstream,upstream,0),daemon=True)
                b=threading.Thread(target=pump,args=(upstream,downstream,1),daemon=True)
                a.start(); b.start(); a.join(10); b.join(10)
        except OSError:
            pass


def tls_records(data):
    """Count TLS record types in an observed TCP byte stream."""
    offset=0; types={}
    while offset+5 <= len(data):
        typ, length=data[offset],int.from_bytes(data[offset+3:offset+5],"big")
        if offset+5+length>len(data): break
        types[typ]=types.get(typ,0)+1
        offset+=5+length
    return types


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, default=ROOT/"evidence")
    parser.add_argument("--screenshots", action="store_true")
    args=parser.parse_args()
    output=args.evidence.resolve(); output.mkdir(parents=True,exist_ok=True)
    results=[]
    def record(name, expected, observed, condition):
        result={"test":name,"expected":expected,"observed":str(observed),"result":"PASS" if condition else "FAIL"}
        results.append(result)
        print(f'[{result["result"]}] {name}: {observed}',flush=True)
        if not condition:
            raise AssertionError(f"{name}: {observed}")
    def status(name, response, expected):
        body=response.json() if response.headers.get("Content-Type","").startswith("application/json") else {}
        record(name, f"HTTP {expected}", f"HTTP {response.status_code} | "+str(body.get("error",body.get("message","Response received"))),response.status_code==expected)
    screenshot_paths=[]
    with tempfile.TemporaryDirectory(prefix="secureshare-test-") as tmp:
        data=Path(tmp)/"data"
        admin_pw=secrets.token_urlsafe(18)
        editor_pw=secrets.token_urlsafe(18)
        viewer_pw=secrets.token_urlsafe(18)
        lock_pw=secrets.token_urlsafe(18)
        initialize(data,"admin",admin_pw)
        port=free_port(); base=f"https://127.0.0.1:{port}"
        cert=str(data/"tls-cert.pem")
        log=open(Path(tmp)/"server.log","w+")
        proc=subprocess.Popen([sys.executable,str(ROOT/"app.py"),"--data-dir",str(data),"serve","--port",str(port)],stdout=log,stderr=log)
        try:
            for _ in range(100):
                try:
                    requests.get(base,verify=cert,timeout=1).raise_for_status();break
                except requests.RequestException:
                    time.sleep(.15)
            else:
                log.seek(0);raise RuntimeError(log.read())
            def req(method,path,token=None,**kwargs):
                headers=kwargs.pop("headers",{})
                if token:headers["Authorization"]="Bearer "+token
                return requests.request(method,base+"/api"+path,headers=headers,verify=cert,timeout=15,**kwargs)
            def login(name,pw):
                response=req("POST","/login",json={"username":name,"password":pw})
                assert response.status_code==200,response.text
                return response.json()["access_token"]
            admin=login("admin",admin_pw)
            record("TLS certificate validation","Verified HTTPS","Certificate accepted by requests with local cert trust",True)
            for username,pw in [("editor1",editor_pw),("viewer1",viewer_pw),("lockeduser",lock_pw)]:
                status("Register "+username,req("POST","/register",json={"username":username,"password":pw,"role":"admin"}),201)
            listed=req("GET","/users",admin).json()["users"]
            users={u["username"]:u for u in listed}
            record("Registration privilege escalation","All new accounts viewer",str([(u["username"],u["role"]) for u in listed]),all(users[n]["role"]=="viewer" for n in ["editor1","viewer1","lockeduser"]))
            status("Admin assigns editor role",req("PATCH",f'/users/{users["editor1"]["id"]}/role',admin,json={"role":"editor"}),200)
            editor=login("editor1",editor_pw); viewer=login("viewer1",viewer_pw)
            status("Missing JWT rejected",req("GET","/files"),401)
            status("Viewer cannot change roles",req("PATCH",f'/users/{users["viewer1"]["id"]}/role',viewer,json={"role":"admin"}),403)
            marker=b"SECURESHARE_PRIVATE_TEST_CONTENT_8b2185c8"
            headers={"Content-Type":"application/octet-stream"}
            status("Viewer upload rejected",req("POST","/files?name=forbidden.txt",viewer,data=marker,headers=headers.copy()),403)
            response=req("POST","/files?name=project-notes.txt",editor,data=marker,headers=headers.copy())
            status("Editor encrypted upload",response,201)
            file_id=response.json()["id"]; path=f"/files/{file_id}"
            status("Viewer cannot download without ACL",req("GET",path+"/download",viewer),404)
            status("Editor grants named-user access",req("POST",path+"/sharing",editor,json={"username":"viewer1"}),200)
            response=req("GET",path+"/download",viewer)
            record("Shared download correctness","HTTP 200 and exact original bytes",f"HTTP {response.status_code}; bytes match: {response.content==marker}",response.status_code==200 and response.content==marker)
            record("Viewer file listing","Only shared file",req("GET","/files",viewer).json(),len(req("GET","/files",viewer).json()["files"])==1)
            status("Viewer cannot grant sharing",req("POST",path+"/sharing",viewer,json={"username":"lockeduser"}),404)
            status("Viewer cannot delete file",req("DELETE",path,viewer),404)
            status("Editor revokes sharing",req("DELETE",path+"/sharing",editor,json={"username":"viewer1"}),200)
            status("Revocation immediately blocks download",req("GET",path+"/download",viewer),404)
            req("POST",path+"/sharing",editor,json={"username":"viewer1"}).raise_for_status()
            response=req("POST","/files",editor,params={"name":"../../outside.txt"},data=marker,headers=headers.copy())
            status("Path traversal filename rejected",response,400)
            status("Windows path traversal rejected",req("POST","/files",editor,params={"name":"..\\outside.txt"},data=marker,headers=headers.copy()),400)
            db=connect(data); keys=load_keys(data/"keys.json")
            try:
                row=db.execute("SELECT * FROM files WHERE id=?",(file_id,)).fetchone()
                pwd=db.execute("SELECT password_hash FROM users WHERE username='editor1'").fetchone()[0]
                record("Encrypted storage + wrapped key","Ciphertext differs, 12-byte nonce, 48-byte wrapped key",f"Ciphertext {len(row['ciphertext'])} bytes; wrapped key {len(row['wrapped_key'])} bytes; marker absent: {marker not in row['ciphertext']}",marker not in row["ciphertext"] and len(row["nonce"])==12 and len(row["wrapped_key"])==48)
                record("bcrypt salted hash","bcrypt prefix; plaintext not stored",f"Stored bcrypt format: {pwd[:4].decode()}; length: {len(pwd)}",pwd.startswith(b"$2") and editor_pw.encode() not in pwd)
                u=db.execute("SELECT * FROM users WHERE username='editor1'").fetchone()
                expired=issue_token(keys,u,ttl=-5)
            finally:db.close()
            status("Expired JWT replay rejected",req("GET","/files",expired),401)
            status("Modified JWT rejected",req("GET","/files",editor+"x"),401)
            for i in range(1,6):
                status(f"Brute-force attempt {i}",req("POST","/login",json={"username":"lockeduser","password":"incorrect123"}),423 if i==5 else 401)
            status("Correct password blocked during lockout",req("POST","/login",json={"username":"lockeduser","password":lock_pw}),423)
            for i in range(5):
                assert req("GET",path+"/download",viewer).status_code==200
            alerts=req("GET","/alerts",admin).json()["alerts"]
            kinds={a["kind"] for a in alerts}
            record("Security alerts triggered","BRUTE_FORCE and UNUSUAL_DOWNLOAD",sorted(kinds),{"BRUTE_FORCE","UNUSUAL_DOWNLOAD"}<=kinds)
            report=req("GET","/audit",viewer).json()
            record("Viewer audit privacy","Personal scope; masked actor; no username fields",f"Scope {report['scope']}; aliases {sorted({e['actor'] for e in report['entries']})}",report["scope"]=="personal" and all(e["actor"].startswith("user-") and "subject" not in e and "entry_hash" not in e for e in report["entries"]))
            status("Viewer cannot inspect security alerts",req("GET","/alerts",viewer),403)
            status("Admin unlocks account",req("POST",f'/users/{users["lockeduser"]["id"]}/unlock',admin),200)
            login("lockeduser",lock_pw)
            record("Account unlock","Correct login allowed","Login HTTP 200 after unlock",True)
            status("Logout revokes token",req("POST","/logout",editor),200)
            status("Revoked JWT replay rejected",req("GET","/files",editor),401)
            editor=login("editor1",editor_pw)
            # Capture TLS wire bytes without root or a packet sniffer.
            relay=TLSRelay(port)
            relay_url=f"https://127.0.0.1:{relay.port}/api{path}/download"
            r=requests.get(relay_url,headers={"Authorization":"Bearer "+viewer,"Connection":"close"},verify=cert,timeout=10)
            relay.thread.join(12)
            wire=bytes(relay.buffers[0]+relay.buffers[1])
            rec_client=tls_records(relay.buffers[0]);rec_server=tls_records(relay.buffers[1])
            tls_ok=r.content==marker and marker not in wire and viewer.encode() not in wire and 23 in rec_server
            record("TLS wire confidentiality","Plaintext returned to client, absent from captured network bytes",f"{len(wire)} observed encrypted TCP bytes; application-data records: {rec_server.get(23,0)}; marker present: {marker in wire}",tls_ok)
            (output/"TLS_wire_observation.txt").write_text("Actual TCP relay observation (not a Wireshark packet capture)\n"
                f"Client->server: {len(relay.buffers[0])} bytes, TLS record types {rec_client}\n"
                f"Server->client: {len(relay.buffers[1])} bytes, TLS record types {rec_server}\n"
                f"Client received exact file bytes: {r.content==marker}\nPlaintext marker present in wire: {marker in wire}\nJWT present in wire: {viewer.encode() in wire}\n",encoding="utf-8")
            # Tamper with ciphertext only in the disposable demo. Restore afterwards.
            db=connect(data); original=db.execute("SELECT ciphertext FROM files WHERE id=?",(file_id,)).fetchone()[0]
            db.execute("UPDATE files SET ciphertext=? WHERE id=?",(bytes([original[0]^1])+original[1:],file_id));db.close()
            status("AES-GCM detects ciphertext tampering",req("GET",path+"/download",viewer),409)
            db=connect(data);db.execute("UPDATE files SET ciphertext=? WHERE id=?",(original,file_id));db.close()
            if args.screenshots:
                from playwright.sync_api import sync_playwright
                with sync_playwright() as pw:
                    browser=pw.chromium.launch(headless=True, executable_path=os.environ.get("SECURESHARE_CHROMIUM"), args=["--no-sandbox","--disable-dev-shm-usage"])
                    context=browser.new_context(ignore_https_errors=True,viewport={"width":1400,"height":900},device_scale_factor=1)
                    page=context.new_page();page.goto(base);page.screenshot(path=str(output/"01_login.png"))
                    page.locator("#username").fill("admin");page.locator("#password").fill(admin_pw);page.locator("#auth-submit").click()
                    page.locator("#files-body tr").first.wait_for();page.screenshot(path=str(output/"02_file_dashboard.png"))
                    page.locator('[data-page="alerts"]').click();page.get_by_text("BRUTE_FORCE",exact=True).wait_for();page.screenshot(path=str(output/"03_security_alerts.png"))
                    page.locator('[data-page="audit"]').click();page.locator("#verify").click();page.locator("#verify-result").wait_for();page.screenshot(path=str(output/"04_audit_verified.png"))
                    browser.close()
            proc.terminate();proc.wait(timeout=10)
            def cli(directory):
                return subprocess.run([sys.executable,str(ROOT/"app.py"),"--data-dir",str(directory),"verify-audit"],capture_output=True,text=True)
            clean=cli(data)
            record("Audit verifier on intact data","Exit 0 / PASS",clean.stdout.strip(),clean.returncode==0)
            for label,sql in [
                ("Edited audit entry","UPDATE audit SET action='fabricated' WHERE seq=2"),
                ("Deleted interior audit entry","DELETE FROM audit WHERE seq=2"),
                ("Deleted final audit entry","DELETE FROM audit WHERE seq=(SELECT MAX(seq) FROM audit)"),
            ]:
                copy=Path(tmp)/label.replace(" ","_");shutil.copytree(data,copy)
                db=connect(copy);db.execute(sql);db.close()
                result=cli(copy)
                record(label+" detected","Exit 1 / FAIL",result.stdout.strip(),result.returncode==1 and "FAIL:" in result.stdout)
            # Actual database files only, not runtime logs or keys.
            record("Plaintext file absent from SQLite database","Unique plaintext marker absent",f"Marker in database: {marker in (data/'secureshare.db').read_bytes()}",marker not in (data/"secureshare.db").read_bytes())
        finally:
            if proc.poll() is None:proc.terminate();proc.wait(timeout=10)
            log.close()
    (output/"test_results.json").write_text(json.dumps(results,indent=2),encoding="utf-8")
    summary=f"{sum(r['result']=='PASS' for r in results)}/{len(results)} checks passed"
    report="SECURESHARE · HTTPS INTEGRATION TESTS\n"+summary+"\n\n"+"\n".join(f"[{r['result']}] {r['test']}\n  Expected: {r['expected']}\n  Observed: {r['observed']}" for r in results)
    (output/"test_results.txt").write_text(report,encoding="utf-8")
    if args.screenshots:
        from playwright.sync_api import sync_playwright
        groups=[
            ("05_attack_defences.png","Attack and defence tests",[r for r in results if any(t in r["test"] for t in ["Path traversal","Windows path","Expired JWT","Brute-force","Correct password blocked","Modified JWT","Revoked JWT"])]),
            ("06_audit_tampering.png","Audit tampering verification",[r for r in results if "Audit verifier" in r["test"] or "audit entry detected" in r["test"]]),
            ("07_tls_and_encryption.png","Encryption and TLS verification",[r for r in results if any(t in r["test"] for t in ["TLS","Encrypted storage","bcrypt","AES-GCM","Plaintext file"])]),
        ]
        with sync_playwright() as pw:
            browser=pw.chromium.launch(headless=True, executable_path=os.environ.get("SECURESHARE_CHROMIUM"), args=["--no-sandbox","--disable-dev-shm-usage"])
            page=browser.new_page(viewport={"width":1380,"height":940})
            for filename,title,items in groups:
                rows="".join(f"<tr><td>{html.escape(r['test'])}</td><td>{html.escape(r['expected'])}</td><td>{html.escape(r['observed'])}</td><td class='pass'>{r['result']}</td></tr>" for r in items)
                page.set_content(f"""<!doctype html><style>body{{background:#f4f7f7;color:#162f37;font:16px 'Segoe UI',Arial;padding:42px}} h1{{font-size:34px;margin:10px 0}}p{{color:#56717a}}table{{border-collapse:collapse;width:100%;background:white;margin-top:25px}}th,td{{text-align:left;padding:14px;border-bottom:1px solid #dce5e8;vertical-align:top}}th{{background:#173943;color:white}}.pass{{color:#007a5a;font-weight:bold}}small{{color:#087b79;font-weight:bold;letter-spacing:2px}}</style><small>SECURESHARE · TEST RUN EVIDENCE</small><h1>{title}</h1><p>Actual HTTPS responses and CLI results captured by tests/run_demo.py. Isolated synthetic test accounts and files. {summary} overall.</p><table><tr><th>Test</th><th>Expected behaviour</th><th>Observed result</th><th>Result</th></tr>{rows}</table>""")
                page.screenshot(path=str(output/filename),full_page=True)
            browser.close()
    print(summary)

if __name__=="__main__":
    main()
