"""Stage 3: deterministic, auditable standardization of Stage 2 raw records.
No fuzzy identity joins or inferred currency; originals remain unchanged.
"""
from __future__ import annotations
import re
import unicodedata
from datetime import date,datetime
from decimal import Decimal,InvalidOperation
from collections import defaultdict
from typing import Iterable

MISSING={'','-','--','N/A','NA','NONE','NULL','NAN','YOK','BELIRSIZ','BILINMIYOR'}
MONTH_TR=['OCAK','SUBAT','MART','NISAN','MAYIS','HAZIRAN','TEMMUZ','AGUSTOS','EYLUL','EKIM','KASIM','ARALIK']
MONTH_EN=['JANUARY','FEBRUARY','MARCH','APRIL','MAY','JUNE','JULY','AUGUST','SEPTEMBER','OCTOBER','NOVEMBER','DECEMBER']
UNIT_ALIASES={'PCS':'PCS','PC':'PCS','EA':'PCS','EACH':'PCS','ADET':'PCS','AD':'PCS','STK':'PCS','STUCK':'PCS',
              'KG':'KG','KILOGRAM':'KG','KILOGRAMS':'KG','G':'G','GRAM':'G','M':'M','METER':'M','METRE':'M','L':'L','LITER':'L','LITRE':'L',
              '100PCS':'100_PCS','1000PCS':'1000_PCS','100ADET':'100_PCS','1000ADET':'1000_PCS'}
CURRENCY_ALIASES={'EUR':'EUR','EURO':'EUR','€':'EUR','USD':'USD','US$':'USD','$':'USD','DOLLAR':'USD','TRY':'TRY','TL':'TRY','₺':'TRY','TURKLIRASI':'TRY'}

def ascii_key(value):
    if value is None:return ''
    s=str(value).strip().replace('İ','I').replace('ı','i')
    s=unicodedata.normalize('NFKD',s)
    return ''.join(c for c in s.upper() if not unicodedata.combining(c))

def compact(value):
    return ''.join(c for c in ascii_key(value) if c.isalnum())

def display_text(value):
    if value is None:return ''
    return ' '.join(str(value).replace('\u00a0',' ').split())

def material_code(value):
    """Trim and uppercase only. Never delete punctuation, zeros, or internal spaces."""
    if value is None:return None
    s=display_text(value).upper()
    return s if compact(s) not in MISSING else None

def material_name(value):
    s=display_text(value)
    return s if compact(s) not in MISSING else None

def supplier_name(value):
    s=display_text(value)
    return s if compact(s) not in MISSING else None

def supplier_candidate_key(value):
    """For search only; NOT an approved supplier identity."""
    s=supplier_name(value)
    return compact(s) if s else None

def parse_decimal(value):
    if value is None or isinstance(value,bool):return None
    if isinstance(value,(int,float,Decimal)):
        try:
            d=Decimal(str(value));return d if d.is_finite() else None
        except InvalidOperation:return None
    s=display_text(value).replace(' ','').replace('\u00a0','').replace('€','').replace('₺','')
    if not s:return None
    if ',' in s and '.' in s:
        s=s.replace('.','').replace(',','.') if s.rfind(',')>s.rfind('.') else s.replace(',','')
    elif ',' in s:s=s.replace(',','.')
    try:
        d=Decimal(s);return d if d.is_finite() else None
    except InvalidOperation:return None

def currency(value):
    key=ascii_key(value).replace(' ','')
    return CURRENCY_ALIASES.get(key) or CURRENCY_ALIASES.get(compact(value))

def unit(value):
    key=compact(value)
    return UNIT_ALIASES.get(key)

def month(value):
    if isinstance(value,(datetime,date)):return value.month
    s=compact(value)
    if s in MONTH_TR:return MONTH_TR.index(s)+1
    if s in MONTH_EN:return MONTH_EN.index(s)+1
    if s.isdigit():
        n=int(s)
        if 1<=n<=12:return n
        if len(s)==6 and 2015<=int(s[:4])<=2100 and 1<=int(s[4:])<=12:return int(s[4:])
    return None

def year(value):
    n=parse_decimal(value)
    if n is None or n!=n.to_integral_value():return None
    i=int(n)
    return i if 2015<=i<=2100 else None

def date_iso(value):
    if value is None:return None
    if isinstance(value,datetime):return value.date().isoformat()
    if isinstance(value,date):return value.isoformat()
    if isinstance(value,(int,float)):
        from openpyxl.utils.datetime import from_excel
        try:
            d=from_excel(value)
            return d.date().isoformat() if hasattr(d,'date') else None
        except Exception:return None
    s=display_text(value)
    for fmt in ('%Y-%m-%d','%d.%m.%Y','%d/%m/%Y','%d-%m-%Y','%Y/%m/%d'):
        try:return datetime.strptime(s,fmt).date().isoformat()
        except ValueError:pass
    return None

def normalize_record(raw:dict):
    """Return (normalized record, issues). Preserve all original fields and source cells."""
    original=dict(raw)
    result={**original}
    problems=[]
    result['raw_material_code']=raw.get('material_code')
    result['raw_material_name']=raw.get('material_name')
    result['raw_supplier']=raw.get('supplier')
    result['raw_currency']=raw.get('currency')
    result['raw_price_unit']=raw.get('price_unit')
    result['raw_period']=raw.get('period')
    result['raw_effective_date']=raw.get('effective_date')
    result['material_code_std']=material_code(raw.get('material_code'))
    result['material_name_std']=material_name(raw.get('material_name'))
    result['supplier_std']=supplier_name(raw.get('supplier'))
    result['supplier_search_key']=supplier_candidate_key(raw.get('supplier'))
    result['material_class_std']=material_name(raw.get('material_class'))
    result['material_grade_std']=material_name(raw.get('material_grade'))
    result['sap_code_std']=material_code(raw.get('sap_code'))
    result['currency_std']=currency(raw.get('currency'))
    result['price_unit_std']=unit(raw.get('price_unit'))
    result['year_std']=year(raw.get('year')) if raw.get('year') is not None else None
    result['month_std']=month(raw.get('period')) if raw.get('period') is not None else None
    result['effective_date_std']=date_iso(raw.get('effective_date')) if raw.get('effective_date') is not None else None
    result['unit_price_std']=parse_decimal(raw.get('unit_price'))
    result['quantity_std']=parse_decimal(raw.get('quantity'))
    result['tool_cost_std']=parse_decimal(raw.get('tool_cost'))
    kind=raw.get('quantity_kind') or ''
    if not result['material_code_std']:problems.append('MISSING_MATERIAL_CODE')
    if not result['supplier_std']:problems.append('MISSING_SUPPLIER')
    if raw.get('currency') is not None and not result['currency_std']:problems.append('UNKNOWN_CURRENCY')
    if raw.get('price_unit') is not None and not result['price_unit_std']:problems.append('UNKNOWN_PRICE_UNIT')
    if raw.get('year') is not None and result['year_std'] is None:problems.append('INVALID_YEAR')
    if raw.get('period') is not None and result['month_std'] is None:problems.append('INVALID_MONTH')
    if raw.get('effective_date') is not None and result['effective_date_std'] is None:problems.append('INVALID_EFFECTIVE_DATE')
    if raw.get('unit_price') is not None and result['unit_price_std'] is None:problems.append('INVALID_UNIT_PRICE')
    if result['unit_price_std'] is not None and result['unit_price_std']<=0:problems.append('NONPOSITIVE_UNIT_PRICE')
    if raw.get('quantity') is not None and result['quantity_std'] is None:problems.append('INVALID_QUANTITY')
    if kind=='EAU_QUOTE' and result['quantity_std'] is not None and result['quantity_std']<0:problems.append('NEGATIVE_EAU')
    if raw.get('tool_cost') is not None and result['tool_cost_std'] is None:problems.append('INVALID_TOOL_COST')
    # A valid standard form is NOT an approved supplier/material match.
    result['standardization_status']='REVIEW' if problems else 'STANDARDIZED_UNVERIFIED'
    result['standardization_issues']=problems
    return result,problems

def standardize_records(records:Iterable[dict]):
    output=[];issues=[]
    for i,raw in enumerate(records):
        item,problems=normalize_record(raw)
        output.append(item)
        for reason in problems:
            issues.append({'source':raw.get('source'),'sheet':raw.get('sheet'),'cell':raw.get('source_cells',{}).get('material_code') or str(raw.get('row')),
                           'reason':reason,'detail':f'Raw record {i+1} requires review'})
    # Flag identity collisions without merging them.
    code_to_names=defaultdict(set)
    for item in output:
        if item['material_code_std'] and item['material_name_std']:
            code_to_names[item['material_code_std']].add(compact(item['material_name_std']))
    for code,names in code_to_names.items():
        if len(names)>1:issues.append({'source':'CROSS_SOURCE','sheet':'','cell':'','reason':'MATERIAL_NAME_CONFLICT',
                                      'detail':f'{code}: {len(names)} distinct descriptions; no automatic merge'})
    return output,issues
