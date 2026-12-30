# RevenueGuard | Healthcare Claims & RCM

An enterprise-style portfolio sandbox for the healthcare billing workflow, built with FastAPI, SQLite, JavaScript and scikit-learn. **Synthetic data only. All payer responses are simulated.** No real claim transmission, insurance verification, or clinical code validation occurs.

## Run on Windows (Python 3.10)
1. Extract the ZIP and open its `RevenueGuard_RCM` folder in Command Prompt.
2. Check `py -3.10 --version`.
3. Run `run.bat`. It creates the virtual environment, installs requirements, initializes the database and asks for an administrator password (12 characters minimum) on the first run.
4. Open http://127.0.0.1:8000/. Sign in as `admin` using the password you chose. No hardcoded password.
5. Optional: in a second Command Prompt in the same folder run `seed.bat`, then refresh. It adds linked synthetic patients, services, draft/submitted/denied/partially paid/paid claims and payment events. Do not run it on a real database.
6. In User management, create billing and analyst users with unique passwords. Use Sign out to change portal.

For subsequent launches use `run.bat` (or `.venv\Scripts\python.exe -m uvicorn rcm_v2:app --host 127.0.0.1 --port 8000`). Stop with Ctrl+C.
API docs: http://127.0.0.1:8000/docs. Health: http://127.0.0.1:8000/health.

## Demonstrate the complete local workflow
- Administrator creates a billing specialist and read-only analyst.
- Billing creates a synthetic patient with a mock payer.
- Create a service linked to that patient: choose a service ID, enter revenue in **integer US cents**, use a fictional code (e.g. DEMO1), and enter a past or current service date.
- Create a claim using that service ID and three local validation flags. The service determines amount and payer. A database constraint prevents duplicates.
- Inspect denial risk and explanation, then submit a validated draft.
- Simulate payer denial with a reason, correct the flags, resubmit, and simulate acceptance.
- Reconcile payments using unique references. Duplicate identical remittances are idempotent, and excessive payments are rejected.
- View payer events, aging, revenue leakage, overview and analytics; export CSV. Admin can view audit events.
- Analyst can inspect reports but cannot perform billing writes.

## Tests and tools (second terminal)
```cmd
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe evaluate_model.py
.venv\Scripts\python.exe pipeline.py
.venv\Scripts\python.exe backup.py
```
The tests use temporary databases, not your local project DB. The model report is in docs/synthetic_model_evaluation.json. Exports use bronze JSON, silver CSV and gold payer totals. The SQLite backup uses the database backup API and runs an integrity check. Keep backups private.

## Architecture
```
Browser -> rcm_v2 (FastAPI release)
        -> account/session roles + validation
        -> patient -> service -> claim -> mock payer events
        -> denial/correction -> simulated acceptance -> remittance ledger
        -> SQLite WAL + constraints + indices
        -> analytics / risk model / exports
```
Original app.py, upgrade.py, enterprise.py and accounts.py are retained as underlying modules. **Launch rcm_v2:app only.** It replaces revised endpoints and applies schema upgrades. Legacy entry points exist for compatibility tests, not deployment. Review docs/AUDIT.md before migrating. This repository includes the upgraded local portfolio release.

## Docker (optional, not tested in this environment)
Build `docker build -t revenueguard .`. For local demo use a private persistent volume and set an initial admin password through a secure environment mechanism, then publish only to localhost. The Dockerfile is provided as a starting point, not an audited deployment.

## Scope
No X12 837/835/270/271 documents, clearinghouse connections, live insurance verification, licensed CPT/HCPCS/ICD code sets, PostgreSQL adapter, clinical data, or compliance certification. The model's reported evaluation measures synthetic generation only. No live hospital use without further compliance, security, integration and operational validation.
