# Evidence index

The screenshots and logs in this folder were produced from a real run of `tests/run_demo.py --screenshots` against a disposable HTTPS instance. The script used synthetic, randomly generated passwords and temporary local keys. Neither the passwords nor keys are included.

| File | Evidence |
|---|---|
| 01_login.png | Actual SecureShare sign-in page |
| 02_file_dashboard.png | Actual admin file workspace with encrypted test file |
| 03_security_alerts.png | Actual admin monitoring interface, including brute-force and unusual download alerts |
| 04_audit_verified.png | Actual admin audit interface with successful integrity-check response |
| 05_attack_defences.png | Browser-rendered table from actual test runner HTTP responses |
| 06_audit_tampering.png | Browser-rendered table from actual CLI verifier results on intact and independently tampered copies |
| 07_tls_and_encryption.png | Browser-rendered table from recorded TLS, encryption and bcrypt checks |
| test_results.txt / test_results.json | Full recorded 44-check integration test run |
| unit_test_results.txt | Four focused pytest checks |
| TLS_wire_observation.txt | Actual TLS TCP relay observation; no Wireshark claim |

All 44 integration checks and four focused unit checks passed. The run used Python 3.12, Flask, cryptography, bcrypt and PyJWT.

A real Wireshark screenshot and pcapng capture are not included because packet capture was unavailable. Perform the steps documented in `docs/DEMO_GUIDE.md` on the target laptop.
