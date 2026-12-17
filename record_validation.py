"""V17 procurement validation: independent gates, traceable evidence, fail-closed.

VERIFIED is record-level evidence readiness, not commercial approval or realized savings.
"""
from __future__ import annotations
from collections import defaultdict
from datetime import date,datetime
from decimal import Decimal
from hashlib import sha256
import json,re
from data_standardization import parse_decimal,compact

VALID_CURRENCIES={'EUR','USD','TRY'}
VALID_UNITS={'PCS'}
ACTUAL_KINDS={'NET_PURCHASE_MONTHLY','NET_PURCHASE_ANNUAL_PIVOT'}
PRICE_KINDS={'PRICE_LIST','SAMPLE','CBD','EMAIL','TABLE'}


def _date(value):
    if isinstance(value,datetime):return value.date()
    if isinstance(value,date):return value
    if isinstance(value,str) and value:
        try:return date.fromisoformat(value[:10])
        except ValueError:return None
    return None


def _key(value):return str(value or '').strip().upper()


def _fingerprint(row):
    cells=row.get('source_cells') or {}
    return sha256(json.dumps([row.get('source'),row.get('sheet'),row.get('block'),row.get('row'),cells],sort_keys=True,default=str).encode()).hexdigest()


def validate_records(rows,material_map,supplier_map,comparison_date=None,approved_names=None,allowed_years=None):
    """Validate all supplied records, without editing originals.

    Every record gets field-specific checks and an evidence record. Identical source
    locations are duplicate imports; distinct offers remain separate for review.
    """
    approved_names=approved_names or {}
    results=[];audit=[];locations=defaultdict(list);offers=defaultdict(list)
    for index,raw in enumerate(rows,1):
        r=dict(raw);errors=[];review=[];passed=[]
        code=_key(r.get('material_code_std'));supplier=_key(r.get('supplier_std'))
        canonical=material_map.get(code);supplier_id=supplier_map.get(supplier)
        if not code:errors.append('MATERIAL_CODE_MISSING')
        elif not canonical:review.append('MATERIAL_CODE_NOT_APPROVED')
        else:passed.append('MATERIAL_CODE_APPROVED')
        if not supplier:errors.append('SUPPLIER_MISSING')
        elif not supplier_id:review.append('SUPPLIER_NOT_APPROVED')
        else:passed.append('SUPPLIER_APPROVED')
        name=r.get('material_name_std')
        expected=approved_names.get(canonical) if canonical else None
        if expected and name and compact(name)!=compact(expected):review.append('MATERIAL_NAME_CONFLICT')
        elif name:passed.append('MATERIAL_NAME_PRESENT')
        elif r.get('unit_price_std') is not None:review.append('MATERIAL_NAME_MISSING')
        cells=r.get('source_cells') or {}
        if not r.get('source') or not r.get('sheet') or not isinstance(cells,dict) or not cells:
            review.append('SOURCE_TRACE_INCOMPLETE')
        else:passed.append('SOURCE_TRACE_PRESENT')
        p=parse_decimal(r.get('unit_price_std'));q=parse_decimal(r.get('quantity_std'))
        has_price=r.get('unit_price_std') is not None
        has_quantity=r.get('quantity_std') is not None
        if has_price:
            if p is None or p<=0:errors.append('PRICE_INVALID')
            elif not cells.get('unit_price'):review.append('PRICE_CELL_MISSING')
            else:passed.append('PRICE_CELL_TRACEABLE')
            if r.get('currency_std') not in VALID_CURRENCIES:review.append('CURRENCY_UNKNOWN')
            else:passed.append('CURRENCY_VALID')
            if r.get('price_unit_std') not in VALID_UNITS:review.append('PRICE_UNIT_NOT_PCS')
            else:passed.append('PRICE_UNIT_VALID')
            effective=_date(r.get('effective_date_std'))
            if effective is None:review.append('EFFECT_DATE_MISSING_OR_INVALID')
            elif comparison_date and effective>comparison_date:review.append('EFFECT_DATE_IN_FUTURE')
            else:passed.append('EFFECT_DATE_VALID')
        if has_quantity:
            if q is None:errors.append('QUANTITY_INVALID')
            elif not cells.get('quantity'):review.append('QUANTITY_CELL_MISSING')
            else:passed.append('QUANTITY_CELL_TRACEABLE')
            kind=r.get('quantity_kind')
            if kind in ACTUAL_KINDS:
                y=r.get('year_std')
                if not isinstance(y,int) or (allowed_years and y not in allowed_years):review.append('ANNUAL_VOLUME_YEAR_INVALID')
                else:passed.append('ANNUAL_VOLUME_YEAR_VALID')
                if kind=='NET_PURCHASE_MONTHLY' and r.get('month_std') not in range(1,13):review.append('MONTH_INVALID')
            elif kind=='EAU_QUOTE':
                if q is not None and q<0:errors.append('EAU_NEGATIVE')
                review.append('EAU_NOT_ACTUAL_VOLUME')
            else:review.append('QUANTITY_KIND_UNKNOWN')
        if not has_price and not has_quantity:review.append('NO_PRICE_OR_VOLUME')
        fingerprint=_fingerprint(r)
        locations[fingerprint].append(index)
        if has_price and canonical and supplier_id and p is not None:
            offers[(canonical,supplier_id)].append((index,p,r.get('currency_std'),r.get('effective_date_std'),r.get('price_unit_std')))
        status='REJECTED' if errors else 'REVIEW REQUIRED' if review else 'VERIFIED'
        r.update(quality_status=status,quality_reasons=errors+review,quality_checks_passed=passed,
                 canonical_material_id=canonical,canonical_supplier_id=supplier_id,record_id=index,
                 source_fingerprint=fingerprint)
        results.append(r)
        for severity,problems in [('REJECTED',errors),('REVIEW REQUIRED',review)]:
            for reason in problems:
                audit.append({'record_id':index,'severity':severity,'rule':reason,'source':r.get('source'),
                              'sheet':r.get('sheet'),'cells':cells,'material':code,'supplier':supplier})
    # Duplicates are assessed across the entire import, regardless of load order.
    for indices in locations.values():
        if len(indices)<2:continue
        for i in indices:
            r=results[i-1]
            if r['quality_status']!='REJECTED':r['quality_status']='REVIEW REQUIRED'
            if 'DUPLICATE_SOURCE_LOCATION' not in r['quality_reasons']:r['quality_reasons'].append('DUPLICATE_SOURCE_LOCATION')
            audit.append({'record_id':i,'severity':'REVIEW REQUIRED','rule':'DUPLICATE_SOURCE_LOCATION',
                          'source':r.get('source'),'sheet':r.get('sheet'),'cells':r.get('source_cells'),
                          'material':r.get('material_code_std'),'supplier':r.get('supplier_std')})
    for (material,supplier),items in offers.items():
        distinct={(p,c,d,u) for _,p,c,d,u in items}
        if len(distinct)<=1:continue
        for i,*_ in items:
            r=results[i-1]
            if r['quality_status']!='REJECTED':r['quality_status']='REVIEW REQUIRED'
            if 'CONFLICTING_OFFERS' not in r['quality_reasons']:r['quality_reasons'].append('CONFLICTING_OFFERS')
            audit.append({'record_id':i,'severity':'REVIEW REQUIRED','rule':'CONFLICTING_OFFERS',
                          'source':r.get('source'),'sheet':r.get('sheet'),'cells':r.get('source_cells'),
                          'material':material,'supplier':supplier})
    return results,audit


def summary(records,audit):
    from collections import Counter
    counts=Counter(r.get('quality_status') for r in records)
    rules=Counter(e['rule'] for e in audit)
    return {'total':len(records),'verified':counts['VERIFIED'],'review':counts['REVIEW REQUIRED'],
            'rejected':counts['REJECTED'],'verification_rate':counts['VERIFIED']/len(records)*100 if records else 0,
            'top_issues':rules.most_common(20)}
