# Live presentation checklist

Run the LIVE_DOCKER suite in README before recording. Use two independent browser sessions. Keep API keys and passwords out of screenshots. Included screenshots show a test run, not live Docker evidence.

1. Create two accounts such as alpha and bravo. As alpha deploy samples/hello.zip in Web mode. Show its home page, Logs and the generated Dockerfile in runtime.py.
2. Click Scale and enter 3. Open the app and refresh six times. Show the three hostnames repeating in order. The Network panel also shows X-Instance. Capture the dashboard and Docker Desktop with three running replicas. Scale back to 1.
3. Click Env and enter {"APP_MESSAGE":"Cloud lab"}. This replaces all variables. Show the new message. Restart and check that it remains. Stop and verify the old URL returns HTTP 503. Start again.
4. Wait 10 seconds. Open Usage & billing. Show hours and GiB-hours. Stop, wait again and verify the charge has frozen. Dollar or rupee payments never occur.
5. In bravo's workspace confirm alpha's services are absent. The automated test_service also checks that cross-account read, logs, stop and delete calls return 404. Show the live test results.
6. Upload samples/broken.zip as Web app. Open Logs and highlight the invalid dependency. Delete the failed deployment.
7. Create an IaaS Ubuntu shell. As lab operator choose Shell and run the displayed command in the Mac terminal. Show id, pwd and cat /etc/os-release. Type exit. This session is a restricted Linux container, not a VM or root login.
8. Deploy samples/notes.zip using Persistent app. Add a note, edit it, restart the service and verify the saved text. Delete the note. Explain that end users operate the notebook without seeing the platform. This is a shared demonstration notebook.
9. Delete all services once evidence is saved. Include the report, architecture diagram, source ZIP and your live screenshots or video in the submission.

## REST reference

Base URL is http://127.0.0.1:5050/api. Send Authorization with Bearer followed by a space and the token on all routes except registration and login. JSON endpoints require Content-Type application/json. An interactive login lasts 8 hours. One personal API key per account lasts 365 days or until revoked. Generating a replacement invalidates the previous key.

| Method and path | Input or result |
|---|---|
| POST /register or /login | JSON {"name":"alpha","password":"your-unique-password"} returns a session token |
| POST /logout | Invalidates the current bearer token |
| POST or DELETE /key | Generate or revoke a personal key using a session |
| GET /apps | Active services plus charges for all deployments |
| POST /apps | Multipart name, mode (web, data or shell), file except for shell |
| GET or DELETE /apps/{id} | Details or irreversible deletion |
| POST /apps/{id}/start, /stop or /restart | Apply action to the service |
| POST /apps/{id}/scale | JSON {"count":3} |
| POST /apps/{id}/env | JSON {"APP_MESSAGE":"Demo"} or {} to clear |
| GET /apps/{id}/logs | Build and current instance output |
| GET /apps/{id}/logs?follow=1 | Newline-delimited JSON snapshots every two seconds |

Use API access in the portal to generate a key. In a Bash terminal, run these from the project root. Replace 1 with the actual id returned by deploy.

```bash
read -rs KEY
BASE=http://127.0.0.1:5050/api
curl -H "Authorization: Bearer $KEY" "$BASE/apps"
curl -H "Authorization: Bearer $KEY" -F name=webdemo -F mode=web -F file=@samples/hello.zip "$BASE/apps"
curl -H "Authorization: Bearer $KEY" -H "Content-Type: application/json" -d '{"count":3}' "$BASE/apps/1/scale"
unset KEY
```

Typical responses are 201 for deployment, 400 for bad input, 401 for missing credentials, 404 for absent or unowned apps, 409 for duplicate names, 413 for oversized requests and 422 for failed deployments.
