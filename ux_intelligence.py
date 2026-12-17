"""V20 UX helpers: safe search, filters, suggestions, trace and exports."""
import io
import pandas as pd
from difflib import SequenceMatcher

def search_materials(records, query, limit=30):
    q=str(query or '').strip().casefold()
    if not q:return []
    seen={}
    for row in records:
        code=str(row.get('material_code_std') or row.get('material_code') or '')
        name=str(row.get('material_name_std') or row.get('material_name') or '')
        if not code and not name:continue
        hay=(code+' '+name).casefold()
        if q in hay:score=1.0
        else:score=max(SequenceMatcher(None,q,code.casefold()).ratio(),SequenceMatcher(None,q,name.casefold()).ratio())
        if score<0.68:continue
        key=(code,name)
        if key not in seen or score>seen[key]['score']:seen[key]={'material_code':code,'material_name':name,'score':round(score,3),'status':'SEARCH_SUGGESTION_ONLY'}
    return sorted(seen.values(),key=lambda x:(-x['score'],x['material_code']))[:limit]

def filter_records(rows,project=None,supplier=None,material_class=None,year=None,currency=None,status=None):
    result=[]
    for r in rows:
        checks=[(project,'project'),(supplier,'supplier_std'),(material_class,'material_class_std'),(year,'year_std'),(currency,'currency_std'),(status,'quality_status')]
        if all(not selected or str(r.get(field) or '') in {str(v) for v in selected} for selected,field in checks):result.append(r)
    return result

def source_trace(row):
    return [{'field':k,'source':row.get('source'),'sheet':row.get('sheet'),'cell':v,'value':row.get(k)} for k,v in (row.get('source_cells') or {}).items()]

def excel_report(comparisons,volumes,suppliers,quality,raw):
    bio=io.BytesIO()
    with pd.ExcelWriter(bio,engine='openpyxl') as writer:
        for name,data in [('Price Comparison',comparisons),('Savings',comparisons),('Supplier Analysis',suppliers),('Volume Analysis',volumes),('Data Quality',quality),('Source Audit',raw)]:
            frame=pd.DataFrame(data)
            if not frame.empty:frame=frame.astype(str)
            frame.to_excel(writer,sheet_name=name,index=False)
    return bio.getvalue()
