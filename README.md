# RevenueGuard AI

A healthcare claims demo that uses synthetic records to show how billing teams catch duplicate charges, correct denials and reconcile payments.

**Tech stack**  FastAPI · SQLite · scikit-learn · JavaScript

## What to try

1. Create a claim and try billing the same service again. The database enforces one claim per service.
2. Submit a valid claim to the simulated payer. Correct a denied claim and return it to draft for resubmission.
3. Reconcile payments and review payer totals. Repeating an identical remittance leaves the payment unchanged.

## How it works

The [claims API](app.py) stores financial amounts in integer US cents. [Billing operations](upgrade.py) handle corrections and remittances. [Accounts](accounts.py) separate administrator, billing and read-only analyst access.

The [export pipeline](pipeline.py) writes raw claims to `exports/bronze.json`, valid rows to `exports/silver.csv` and payer totals to `exports/gold.csv`.

## Run locally

Install Python 3.10 with the Windows Python launcher. The batch file requests this version explicitly. Use Git and Windows Command Prompt.

```cmd
git clone https://github.com/Anurag20048/revenueguard-rcm-.git
cd revenueguard-rcm-
run.bat
```

Set an administrator password when prompted. Open [the sign-in page](http://127.0.0.1:8000/) as `admin`. Explore the [API documentation](http://127.0.0.1:8000/docs) or [health endpoint](http://127.0.0.1:8000/health).

For optional demo accounts, set `RCM_BILLING_PASSWORD` and `RCM_ANALYST_PASSWORD` before running the launcher. The usernames are `billing` and `analyst`. Existing accounts retain their passwords.

## Verification

After initialization, use a second terminal at the repository root to run the tests and generate the exports.

```cmd
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe pipeline.py
```

## Scope and limitations

Payer responses are simulated. Denial risk scores illustrate a machine learning workflow on synthetic data. Use synthetic records for local testing.

## Author

[Anurag Pareek](https://github.com/Anurag20048)
