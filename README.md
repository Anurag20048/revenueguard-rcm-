# RevenueGuard AI

**Healthcare Revenue Cycle Management & Intelligent Claims Analytics**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![SQLite](https://img.shields.io/badge/SQLite-Database-003B57)
![Machine Learning](https://img.shields.io/badge/Machine%20Learning-scikit--learn-F7931E)

## Overview

RevenueGuard AI is a healthcare revenue cycle management portfolio application that brings claims processing, denial risk analysis, payment reconciliation and financial reporting into a unified web platform. It uses synthetic healthcare records to demonstrate operational workflows and data-driven decision making.

## Core capabilities

- Patient and service record management
- Claim validation and simulated payer submission
- Machine learning-based denial risk scoring and feature contributions
- Denial correction and claim resubmission
- Remittance reconciliation and duplicate payment detection
- Accounts receivable aging and revenue leakage identification
- Financial dashboards, CSV exports and audit trails
- Persistent user accounts, password hashing and revocable sessions

## Role-based workspaces

| Workspace | Primary functions |
| --- | --- |
| Administrator | User administration, account access, operations and audit |
| Billing specialist | Patient records, claims, denial correction and payments |
| Data analyst | Read-only financial analytics, risk analysis and reporting |

## Technology stack

| Layer | Technology |
| --- | --- |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Frontend | HTML5, CSS3, JavaScript |
| Database | SQLite |
| Machine learning | scikit-learn, logistic regression |
| Data processing | Python, JSON, CSV |
| Authentication | PBKDF2-HMAC-SHA256, cookie sessions, role-based authorization |
| DevOps | Docker, Docker Compose, GitHub Actions |
| Testing | unittest, FastAPI TestClient |

## Architecture

```mermaid
flowchart TD
    A[Login] --> B[Session and role authorization]
    B --> C[Admin workspace]
    B --> D[Billing workspace]
    B --> E[Analyst workspace]
    C --> F[FastAPI services]
    D --> F
    E --> F
    F --> G[(SQLite)]
    F --> H[Denial risk model]
    G --> I[Analytics pipeline]
    I --> J[CSV and JSON exports]
```

## Getting started

### Prerequisites

- Python 3.10 or later
- Git

### Windows

```cmd
git clone https://github.com/Anurag20048/revenueguard-rcm-.git
cd revenueguard-rcm-
run.bat
```

Set an administrator password when prompted. Open http://127.0.0.1:8000 and sign in as `admin`.

To initialize billing and analyst accounts, set the following environment variables in CMD before starting the application, replacing the example values with your own passwords.

```cmd
set RCM_BILLING_PASSWORD=YOUR_BILLING_PASSWORD
set RCM_ANALYST_PASSWORD=YOUR_ANALYST_PASSWORD
run.bat
```

The corresponding usernames are `billing` and `analyst`. Existing accounts retain their stored passwords.

### Application endpoints

| Endpoint | Purpose |
| --- | --- |
| / | Sign-in page |
| /portal/admin | Administration |
| /portal/billing | Billing operations |
| /portal/analyst | Analytics |
| /docs | Interactive API documentation |
| /health | Application health |

## Data analytics

Generate local Bronze, Silver and Gold analytics exports:

```bash
python pipeline.py
```

Financial values are stored as integer US cents. The included synthetic dataset supports repeatable workflow demonstrations without using real patient information.

## Testing

```bash
python -m unittest discover -s tests -v
```

A GitHub Actions workflow is included for automated backend test execution.

## Repository structure

```text
revenueguard-rcm-/
├── app.py
├── upgrade.py
├── enterprise.py
├── accounts.py
├── seed.py
├── pipeline.py
├── static/
│   ├── login.html
│   └── index.html
├── tests/
├── .github/workflows/
├── requirements.txt
├── Dockerfile
├── compose.yaml
└── run.bat
```

## Author

**Anurag Pareek**

[GitHub](https://github.com/Anurag20048)

Developed as a healthcare technology and data analytics portfolio project.
