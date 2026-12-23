# Practical demonstration and screenshot guide

## Before presenting
Start SecureShare using README instructions. Use synthetic test users and harmless sample files. Keep the production/local data directory backed up and private. Do not send real credentials or confidential documents. Use separate private browser windows for separate user accounts.

## Part A — Feature walkthrough
1. Show the HTTPS login page.
2. Create editor1 and viewer1 accounts, then log in as admin and assign editor role.
3. Log in as editor1 and upload a file.
4. Share the file with viewer1. Log in as viewer1; download successfully.
5. Revoke access. Refresh viewer1's file library; it disappears.
6. Show admin's audit trail and verification result; show viewer's masked personal report.

## Part B — Attack and defence demonstrations

Use the bundled runner:

```powershell
.\.venv\Scripts\python.exe tests/run_demo.py
```

It creates a temporary local HTTPS service and automatically runs these and other checks:
- **Brute-force resistance:** Deliberately submit an incorrect password for one test account five times. First four requests return 401; the fifth and even the correct password during the lockout return 423. Admin receives BRUTE_FORCE alert and can unlock account.
- **Expired token replay:** The test fixture uses the isolated service's JWT key to create an already-expired, otherwise correctly signed token and submits it to /api/files. HTTP 401 proves expiration validation. In a live classroom walkthrough, retain a test token past its 15-minute expiry and resend it.
- **Path traversal:** Submit a filename such as `../../outside.txt` or `..\outside.txt` to this local test service. HTTP 400 rejects the unsafe name; the payload does not get written to a path.
- **Broken access control:** Viewer cannot upload, change roles, grant sharing or download unshared files. The ACL grantee can download until permission is revoked.
- **File tampering:** In temporary data, alter one ciphertext byte. AES-GCM verification fails and returns HTTP 409; the alert appears.
- **Audit integrity:** Run verifier against intact data (PASS). The runner copies the data into three independent disposable directories and edits one entry, deletes an interior entry, then deletes the tail entry. The verifier returns FAIL in all three cases.

For a safe classroom demo you can show the test runner in the terminal, then open the generated files in evidence/. Screenshots of automated response tables are labeled as such; they are not screenshots of a third-party tool.

## Part C — Real Wireshark capture on Windows

This step requires installing Wireshark with Npcap loopback capture support. It is separate from the included encrypted TCP relay observation.

1. Start SecureShare from PowerShell (`python app.py serve` using your activated environment or exact executable from README).
2. Open Wireshark, select **Adapter for loopback traffic capture** (on Windows with Npcap). On Linux select the `lo` interface.
3. Set a display filter: `tcp.port == 5443`. Start capturing.
4. Open the SecureShare website in a new private browser window (HTTPS). Log in and upload a synthetic text file containing a unique marker e.g. `SECURESHARE_TEST_MARKER_123`. Download it.
5. Stop capture. Try display filter `tls && tcp.port == 5443`. If Wireshark does not automatically identify TLS on port 5443, select a packet and use Analyze → Decode As → TLS.
6. Observe TLS handshake and application-data records. With TLS 1.3, encrypted records may appear as Application Data, including encrypted handshake traffic.
7. Right-click a packet → Follow → TCP Stream. In the encrypted stream, search for the marker or the synthetic password; neither should appear in readable plaintext. Do not configure TLS session key logging or decryption for this check.
8. Take screenshots of the TLS packet list and the encrypted stream. Save as `evidence/Wireshark_TLS.png` and `evidence/Wireshark_Encrypted_Stream.png`. Save the capture as `evidence/SecureShare_TLS.pcapng` if requested by faculty.

**Evidence distinction:** The supplied TLS observation verifies actual forwarded encrypted TCP bytes, but it does not replace these Wireshark screenshots. The execution environment used for the packaged tests has no permitted packet-capture interface. Complete this step locally.

## Part D — Explain the verifier in class

The first event references 64 zeroes. Each later event contains the previous HMAC. The verifier recalculates its HMAC and verifies sequence continuity. The separately signed count and final HMAC detect deletion of the most recent event even if the remaining chain is valid. Run:

```powershell
.\.venv\Scripts\python.exe app.py verify-audit
```

To demonstrate failure without risking your project data, use the disposable tamper cases in the test runner (above). It prints the actual CLI results for all cases.

## Presentation-ready summary
"Our project protects files using three security layers: authentication and role/file-level authorization, TLS and AES-GCM encryption, and an HMAC-linked audit log. It also detects repeated failed login attempts and unusual downloads. We test the controls with local synthetic attacks and use the verifier to identify changed or removed audit entries."
