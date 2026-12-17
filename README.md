# Purchasing Quick Quote | Controlled Prototype

## Purpose
Upload baseline Excel price and volume sources once, then upload `.msg`, `.eml` or CBD `.xlsx` to create *reviewable* quote candidates. Review material identity, supplier, timestamp, currency and offer status before approval. Compare approved EUR/PCS inputs with verified annual volume.

## Installation
`pip install -r requirements.txt`
`streamlit run app.py`
`python -m pytest -q tests`

## Critical quote-version rules
- An Outlook `.msg` is one saved message containing the latest message and often quoted older messages. The parser considers only the current body section when a recognizable reply boundary is present.
- The most recent message timestamp alone does NOT establish that every line of a copied historical price table is a new offer. Such ambiguous tables must be reviewed.
- Multiple products in one HTML table remain separate records. A later explicit quote can supersede an older quote for the same approved material and supplier; conflicting same-timestamp offers are blocked.
- The program never assumes an email sender is an approved supplier entity; approvals must be checked against company Supplier Master.
- The `.msg` parser uses `extract-msg`; real `.msg` samples are required for layout-specific acceptance tests.
- CBD is parsed conservatively: uncertain cell-to-label relationships, formula caches, units or currency remain REVIEW REQUIRED.

## Storage
Local SQLite is a **prototype**. A Streamlit Community Cloud restart may delete local database files. Use IT-approved PostgreSQL, SSO, encryption, backups and audit controls before production deployment. Do not upload confidential files to public GitHub or unapproved hosting.

## Not yet production certified
- The three actual company Excel source layouts are not fully reconciled by this prototype.
- `.msg` reply/forward layouts, embedded message attachments, nested tables, and copied old offers cannot be guaranteed 100% correct without approved real test samples.
- Outlook mailboxes are not accessed automatically. Users upload exported files.
- Approval currently records an approver name, not a verified enterprise identity; it must not be treated as formal purchase authorization.
- EUR conversion and annual volume in Quick Comparison require explicitly validated user input.
