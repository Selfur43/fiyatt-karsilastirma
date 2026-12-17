"""Stage 1: source-format detection only. Never extracts business records.
No filenames, supplier names or prices are required for classification.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from collections import defaultdict
from io import BytesIO
import hashlib
import re
import unicodedata
from openpyxl import load_workbook

MONTHLY='MONTHLY_PURCHASING'
PIVOT='SUPPLIER_YEAR_PIVOT'
SAMPLE='SAMPLE_TRACKING'
PRICE='MATERIAL_PRICE_LIST'
CBD='CBD_COST_BREAKDOWN'
EMAIL_TABLE='EMAIL_TABLE'
EMAIL_TEXT='EMAIL_TEXT'
UNKNOWN='UNKNOWN'

# Six logical sources: monthly/pivot are two layouts of one purchasing source;
# HTML and plain-text emails are separate input forms.
ALIASES={
 'material_no':['Malzeme No'],
 'material_code':['Malzeme Kodu','Material Code'],
 'material_class':['Malzeme Sınıfı','Malzeme Sinifi'],
 'supplier':['Firma','Supplier','Supplier Name'],
 'net_purchase':['Net Alım','Net Alim'],
 'period':['Dönem','Donem'],
 'year':['Yıl','Yil'],
 'drawing':['DRAWING NR','DRAWING NO','Drawing Number','Vibracoustic Part #'],
 'description':['DESCRIPTION','Material Name','Part Name (i.e... Outer, Inner)'],
 'eau':['EAU','Requested Volume / Year','Requested Volume/ Year'],
 'unit_price':['UNIT PRICE'],
 'tool_cost':['TOOL COST','TOTAL TOOL COST'],
 'unit':['Birim','Unit'],
 'sap':['SAP Code'],
 'eur':['Unit Price €','Unit Price EUR'],
 'usd':['Unit Price $','Unit Price USD'],
 'try':['Unit Price TL','Unit Price TRY'],
 'effective':['Effect Date'],
 'updated':['Update Date'],
 'delivery':['Delivery Conditions'],
 'material_grade':['Material Grade'],
 'mpb':['MPB (Index)','Material Index'],
 'weight':['NET PART WEIGHT','Net Weight'],
 'total_cost':['Total Cost'],
 'piece_title':['Vibracoustic Piece Price Breakdown'],
 'tooling_title':['Tooling Quotation Form'],
}

def normalize(value):
    if value is None:return ''
    s=str(value).strip().replace('\u00a0',' ').replace('İ','I').replace('ı','i')
    s=unicodedata.normalize('NFKD',s).upper()
    return ''.join(c for c in s if c.isalnum() or c in '€$')

INDEX=defaultdict(set)
for key,variants in ALIASES.items():
    for variant in variants:INDEX[normalize(variant)].add(key)

def field_of(value):
    keys=INDEX.get(normalize(value),set())
    return next(iter(keys)) if len(keys)==1 else None

@dataclass
class Finding:
    sheet:str
    source_type:str
    confidence:str
    header_row:int|None
    fields:dict
    evidence:list
    warnings:list

@dataclass
class Report:
    filename:str
    sha256:str
    status:str
    detected_types:list
    findings:list
    warnings:list
    def to_dict(self):
        d=asdict(self)
        return d

def _header_candidates(ws,max_rows=100,max_cols=240):
    for r in range(1,min(ws.max_row,max_rows)+1):
        fields=defaultdict(list)
        for row in ws.iter_rows(min_row=r,max_row=r,min_col=1,max_col=min(ws.max_column,max_cols)):
            for cell in row:
                field=field_of(cell.value)
                if field:fields[field].append(cell.coordinate)
        yield r,dict(fields)

def _year_columns(ws,header_row):
    years={}
    for row in ws.iter_rows(min_row=1,max_row=header_row,max_col=min(ws.max_column,240)):
        for cell in row:
            v=cell.value
            if isinstance(v,(int,float)) and not isinstance(v,bool) and int(v)==v and 2015<=v<=2035:
                years[int(v)]=cell.coordinate
            elif isinstance(v,str) and re.fullmatch(r'20(?:1[5-9]|2\d|3[0-5])',v.strip()):
                years[int(v.strip())]=cell.coordinate
    return years

def _distinct(fields,required):
    return all(len(fields.get(k,[]))==1 for k in required)

def inspect_sheet(ws):
    findings=[]
    monthly={'material_no','material_code','material_class','supplier','net_purchase','period','year'}
    pivot={'material_no','material_code','material_class','supplier'}
    sample={'drawing','description','eau','supplier','unit_price'}
    price={'material_code','description','supplier'}
    for r,fields in _header_candidates(ws):
        present=set(fields)
        if monthly<=present:
            warn=[] if _distinct(fields,monthly) else ['Duplicate required headings: verify table blocks']
            findings.append(Finding(ws.title,MONTHLY,'HIGH' if not warn else 'REVIEW',r,{k:fields[k] for k in sorted(monthly)},['All seven monthly purchasing headings'],warn))
            break
        years=_year_columns(ws,r) if pivot<=present else {}
        if pivot<=present and len(years)>=2:
            findings.append(Finding(ws.title,PIVOT,'HIGH' if _distinct(fields,pivot) else 'REVIEW',r,{**{k:fields[k] for k in sorted(pivot)},'year_columns':years},[f'{len(years)} year headings in header region'],[] if _distinct(fields,pivot) else ['Repeated pivot heading']))
            break
        if sample<=present:
            # Repeated DRAWING NR anchors are valid separate blocks; preserve all coordinates.
            warn=[]
            if len(fields['drawing'])>1:warn.append('Multiple horizontal offer blocks; separate them during Stage 2')
            findings.append(Finding(ws.title,SAMPLE,'HIGH' if not warn else 'REVIEW',r,{k:fields[k] for k in sorted(sample)},['DRAWING NR + DESCRIPTION + EAU + SUPPLIER + UNIT PRICE'],warn))
            break
        if price<=present and ({'eur','usd','try'} & present):
            required=price|({'eur','usd','try'}&present)
            findings.append(Finding(ws.title,PRICE,'HIGH' if _distinct(fields,required) else 'REVIEW',r,{k:fields[k] for k in sorted(required)},['Material price list and currency-specific price columns'],[] if _distinct(fields,required) else ['Duplicate fields; resolve before extraction']))
            break
    # Form-layout CBD has labels in different rows and must not be mistaken for a row table.
    labels=defaultdict(list)
    for row in ws.iter_rows(min_row=1,max_row=min(ws.max_row,115),max_col=min(ws.max_column,30)):
        for cell in row:
            key=field_of(cell.value)
            if key:labels[key].append(cell.coordinate)
    cbd_core={'drawing','eau','description'}
    title=normalize(ws.title)
    if (cbd_core<=set(labels) and ('PIECEPRICE' in title or 'piece_title' in labels)):
        findings.append(Finding(ws.title,CBD,'HIGH',None,{k:labels[k] for k in sorted(cbd_core)},['CBD form labels distributed across cells'],['Label positions detected; values are NOT extracted in Stage 1']))
    elif 'TOOLING' in title and ('tool_cost' in labels or 'tooling_title' in labels):
        findings.append(Finding(ws.title,CBD,'MEDIUM',None,{k:labels[k] for k in labels if k in {'tool_cost','drawing','tooling_title'}},['CBD tooling quotation sheet'],['Link to Piece Price sheet during Stage 2']))
    return findings

def inspect_email(blob,filename):
    raw=blob.decode('utf-8-sig',errors='replace')
    html=bool(re.search(r'<table\b|<tr\b|<td\b',raw,re.I))
    text=bool(re.search(r'\b(?:EUR|USD|TRY|EURO)\b|€|\$',raw,re.I))
    if html:
        f=Finding('EMAIL',EMAIL_TABLE,'MEDIUM',None,{},['HTML table tags detected'],['Supplier/material/price relationships require Stage 2 review'])
    elif text:
        f=Finding('EMAIL',EMAIL_TEXT,'MEDIUM',None,{},['Currency token detected in email text'],['Text extraction is not performed in Stage 1'])
    else:
        f=Finding('EMAIL',UNKNOWN,'LOW',None,{},[],['No recognizable offer format'])
    return [f]

def inspect_bytes(blob:bytes,filename:str)->Report:
    digest=hashlib.sha256(blob).hexdigest()
    warnings=[];findings=[]
    if not blob:return Report(filename,digest,'ERROR',[],[],['Empty file'])
    suffix=filename.lower().rsplit('.',1)[-1]
    if suffix in {'txt','eml','html','htm'}:
        findings=inspect_email(blob,filename)
    elif suffix in {'xlsx','xlsm'}:
        try:
            wb=load_workbook(BytesIO(blob),read_only=True,data_only=True)
            for ws in wb:
                try:
                    fs=inspect_sheet(ws)
                    findings.extend(fs)
                    if not fs:warnings.append(f'{ws.title}: no recognized format')
                except Exception as exc:
                    warnings.append(f'{ws.title}: inspection failed: {type(exc).__name__}: {exc}')
            wb.close()
        except Exception as exc:
            return Report(filename,digest,'ERROR',[],[],[f'Workbook cannot be read: {type(exc).__name__}: {exc}'])
    else:
        return Report(filename,digest,'UNSUPPORTED',[],[],['Supported: .xlsx, .xlsm, .txt, .eml, .html'])
    types=sorted(set(f.source_type for f in findings if f.source_type!=UNKNOWN))
    status='RECOGNIZED' if types and all(f.confidence=='HIGH' for f in findings) else ('REVIEW' if types else 'UNKNOWN')
    return Report(filename,digest,status,types,[f.to_dict() if hasattr(f,'to_dict') else asdict(f) for f in findings],warnings)
