# Release status and deployment boundary

This ZIP contains every source and configuration file needed to run the **Quick Quote Comparison prototype** as a standalone Streamlit application. It does not contain the historical six-stage Purchasing Intelligence project modules, because those modules were not available for reliable integration in this build. Do not overwrite the production GitHub main branch without a backup and acceptance tests.

Implemented: local SQLite schema, basic monthly/price Excel ingestion, .eml/.msg parsing, HTML table and plain text candidates, basic CBD candidate extraction, timestamp conflict checks, review/approval queue, manual EUR savings calculator, tests and CI.

Not implemented or certified: comprehensive 2024-2026 sample tracking extraction, pivot reconciliation, nested/embedded MSG threads, row-level supersession of copied historical quote tables, corporate supplier identity validation, authoritative FX, automatic annual-volume-to-offer joins, PostgreSQL, SSO, complete five BI dashboards and end-to-end real-data reconciliation.

For enterprise use, supply an IT-approved PostgreSQL service and authorized anonymized MSG samples with expected quote outcomes. Approval in this prototype is not a formal procurement authorization.
