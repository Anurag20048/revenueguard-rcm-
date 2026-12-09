# RevenueGuard AI v3

Healthcare Revenue Cycle Management portfolio application using synthetic US healthcare data.

## Features
Claims, role-based access, patient and service records, simulated payer submission, denial correction, remittance reconciliation, AR aging, leakage detection, synthetic logistic regression risk scoring, audit logs and CSV analytics exports.

## Run locally
Windows: run `run.bat` and set an admin password when prompted. Open http://127.0.0.1:8000 and sign in as `admin`. Set RCM_BILLING_PASSWORD and RCM_ANALYST_PASSWORD in your environment to enable other roles.

API docs: http://127.0.0.1:8000/docs

Tests: `python -m unittest discover -s tests -v` after installing requirements. Analytics: `python pipeline.py`.

Amounts are integer US cents. Docker and GitHub Actions configurations are included.

## Limitations
Portfolio sandbox only. No real patient information. Payer submissions and training data are synthetic. PostgreSQL, production identity management, real EDI connectivity and healthcare compliance validation are not complete. GitHub source includes minor modifications from the local v3 archive; CI and browser verification are required.
