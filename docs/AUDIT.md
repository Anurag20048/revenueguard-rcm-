# Source audit and release verification

## Input
GitHub: Anurag20048/revenueguard-rcm-, main. Retrieved README, app, upgrade, enterprise, accounts, pipeline, seed, launcher, requirements, gitignore, two HTML pages and two test modules using the connected GitHub file API. Full git clone was blocked by the environment's certificate chain; complete repository inventory and commit SHA were not verified. These retrieved files form the base of this ZIP. No modifications were pushed.

## Findings and fixes
- Claim creation originally accepted arbitrary service ID, payer and billed amount. New release requires a service linked to an existing patient and derives payer/amount. Database trigger and unique constraint enforce it even during concurrent requests.
- Service and patient records were disconnected. Additive service patient, service date and fictional procedure code fields introduce the relationship.
- No durable simulated response history. Added payer_events, submission attempts and explicit simulated acceptance/denial. New claims require simulated acceptance before payments.
- Core account roles existed, but audit endpoint was visible to every authenticated account. Release limits audit to admin and adds single-process login rate limiting, password confirmation and 12-character initial password.
- SQLite now enables WAL, busy timeout, foreign keys, indices and balance checks. Snapshot backup tool included.
- New overview with payer bar chart, high-risk queue, collection percentage, unbilled amount and open denials. Uses local API data rather than hard-coded totals.
- CSV export selects explicit fields and escapes spreadsheet formula prefixes. Bronze/silver/gold pipeline updated for new claim fields.
- Synthetic logistic regression evaluation now includes independent synthetic samples, ROC AUC, average precision, Brier score and confusion matrix. Not externally validated.
- Added Windows bootstrap/seed and Docker build definition. Original legacy module APIs are not intended as production entry points.
- Existing records are not overwritten by migration. Legacy claims missing linked patients are counted on the dashboard; they must be reconciled manually from an authorized source. Back up an existing DB first. For clean demonstration, use a new database.

## Limitations and next steps
This is a tested local portfolio release, not a production healthcare system. The patient registry is basic, and claims use a one-service/one-claim model rather than true multi-line insurance claims. Fictional procedure codes only receive format checks. The existing AR report uses current balances and creation dates, not historical ledger snapshots. Simulated responses are chosen by users and no network transmission occurs.
PostgreSQL migration, live payer/clearinghouse integration, licensed code-set matching, multifactor authentication, shared rate limiting, robust recovery, PHI retention/consent, formal threat modeling, external security review, EDI and compliance assessment remain pending. Browser-level visual testing and Windows/Docker execution were not possible here. Use Python 3.10 on Windows per launcher; tests ran with Python 3.12 in the execution environment.
