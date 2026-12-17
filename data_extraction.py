"""Stage 2 compatible adapter for the six dedicated purchasing source readers.
Keeps the Stage 1-6 Streamlit application and validation pipeline unchanged.
"""
from source_readers import extract

FIELDS=['source','sheet','block','row','material_code','material_name','supplier','material_class','material_grade','sap_code','year','period','quantity','quantity_kind','unit_price','currency','price_unit','tool_cost','effective_date','source_cells','status']

def extract_bytes(blob,filename,report=None):
    from source_intelligence import inspect_bytes
    report=report if report is not None else inspect_bytes(blob,filename)
    if report.status in ('ERROR','UNSUPPORTED'):
        return [],[{'source':filename,'sheet':'','cell':'','reason':'SOURCE_UNREADABLE','detail':str(report.warnings)}],report
    rows,notes=extract(blob,filename)
    issues=[{'source':src,'sheet':sheet,'cell':'','reason':reason,'detail':detail} for src,sheet,reason,detail in notes]
    return rows,issues,report
