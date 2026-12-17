# Purchasing Intelligence V17 | Record Validation

## GitHub deployment
Replace the complete `app.py` and add `record_validation.py`. Add `tests/test_record_validation.py`. Other Python modules are included in this ZIP for a consistent complete deployment. Keep the directory structure unchanged.

```bash
pip install -r requirements.txt
python -m pytest -q tests
streamlit run app.py
```

## Automated checks
- Material Code against approved Material Master; Material Name against approved description when available.
- Supplier against approved Supplier Master; distinct suppliers never share price identity without approved mapping.
- Annual Volume year/month, signed Net Alım, and EAU quote volume kept separate.
- Unit Price positive and traceable to source cell.
- EUR/USD/TRY and PCS units, effective date not in the future.
- Duplicate source locations and conflicting offers for the same canonical material/supplier.
- Source file, sheet and source cell traceability.

## Status
- **VERIFIED**: all applicable record checks passed. Does not mean an offer is commercially accepted.
- **REVIEW REQUIRED**: missing approval, uncertain source, date, unit, currency or conflicting records.
- **REJECTED**: invalid mandatory identity or numeric values.

Stage 5 calculations consume only VERIFIED records. An unknown or uncertain field never silently becomes a verified price or quantity. Commercial and FX controls from Stage 5 remain additional gates.

## Limitations
- Historical source changes, approval revocation, access control and immutable audit storage require an IT-approved database and identity service. Current Streamlit session data is temporary.
- Actual business workbooks have not all been tested end to end. Automated tests are synthetic.
- Do not upload confidential procurement workbooks to GitHub or an unapproved cloud environment.

## V18 price comparison
- New `price_comparison.py` computes A: unit price difference, B: annual current and alternative spend, C: potential annual savings using Decimal.
- The Purchasing Analytics tab shows all eligible alternatives and a separate best-price-per-incumbent view.
- Multiple current suppliers are kept separate when their allocation quantities are verified; no implicit blending.
- Ambiguous prices and annual volumes are blocked and reported.
- Negative savings remain visible; tooling is separately shown and first-year net is computed only when known.
- `VERIFIED` record status does not substitute Stage 5 commercial eligibility.

## V19 Business Intelligence
Five connected dashboard pages are provided in `bi_pages.py`: Executive Overview, Material Price Comparison, Supplier Analysis, Annual Volume Analysis and Data Quality Center. Shared material/supplier/year filters update the comparison views. Price drill-down includes source references, and filtered results can be exported to Excel.

The dashboard uses only Stage 5 eligible comparisons. Empty charts stay empty; no simulated supplier values are inserted. Data-quality status is separate from commercial eligibility. Current-year projected volumes are labeled. Company production acceptance still requires reconciliation against real authorized source workbooks and approval of access/security controls.

## V20 User Experience
- `ux_intelligence.py`: material code/name instant search suggestions, multi-field filters, source-cell trace, six-sheet Excel report.
- Search similarity does not authorize material identity mapping.
- Streamlit session is temporary; DuckDB/PostgreSQL/SQLite persistent storage is not activated without IT-approved architecture and access controls.
- Production acceptance requires reconciliation against real authorized company data.

## V21 automated quality gate
- `tests/test_acceptance_15.py`: 15 mandatory synthetic procurement acceptance scenarios.
- `.github/workflows/tests.yml`: GitHub Actions runs all tests on Python 3.11 and 3.12 for each push and pull request, and uploads JUnit results.
- `source_store.py`: replaces only the selected source within the current Streamlit session; no unrelated source is cleared.
- To prevent merging failing code, enable GitHub branch protection and require the **Purchasing CI / tests** status check in repository settings.
- This suite is a release gate for code regressions, not evidence of reconciliation against restricted real company source files. Before production use, run an authorized, anonymized golden-dataset comparison with expected row counts and source-cell-level values.
