"""Supplier Master and conservative row-quality gates. Never infer supplier identity."""
from collections import defaultdict
from datetime import date
from data_standardization import supplier_name,compact,parse_decimal

FIELDS=['source_value','supplier_id','legal_name','country','approved']

def build_supplier_master(rows):
    """Approve aliases only if identity and legal-name evidence is nonconflicting.

    Same spelling never proves that two legal entities are identical. The approved
    Supplier Master is the authority; inconsistent approved rows are quarantined.
    """
    candidates=defaultdict(set);legal_names=defaultdict(set);issues=[]
    for n,row in enumerate(rows,2):
        alias=supplier_name(row.get('source_value'))
        sid=supplier_name(row.get('supplier_id'))
        approved=str(row.get('approved','')).strip().upper() in ('YES','TRUE','EVET','1')
        if not approved or not alias or not sid:
            issues.append({'row':n,'reason':'UNAPPROVED_OR_INCOMPLETE_SUPPLIER'});continue
        sid=sid.upper();alias=alias.upper()
        candidates[alias].add(sid)
        legal=supplier_name(row.get('legal_name'))
        if legal:legal_names[sid].add(compact(legal))
    conflicted_ids={sid for sid,names in legal_names.items() if len(names)>1}
    for sid in sorted(conflicted_ids):
        issues.append({'reason':'SUPPLIER_LEGAL_NAME_CONFLICT','supplier_id':sid})
    mapping={}
    for alias,ids in candidates.items():
        if len(ids)!=1:
            issues.append({'reason':'SUPPLIER_ALIAS_COLLISION','alias':alias,'supplier_ids':sorted(ids)})
        elif next(iter(ids)) in conflicted_ids:
            issues.append({'reason':'SUPPLIER_ALIAS_QUARANTINED','alias':alias})
        else:
            mapping[alias]=next(iter(ids))
    return mapping,issues

def quality_gate(rows,material_map,supplier_map,comparison_date=None):
    """VERIFIED here means row fields and identity validated, not an accepted commercial offer."""
    results=[];issues=[];seen=set()
    for index,raw in enumerate(rows,1):
        r=dict(raw);errors=[];review=[]
        code=str(r.get('material_code_std') or '').strip().upper()
        supplier=str(r.get('supplier_std') or '').strip().upper()
        material=material_map.get(code);sid=supplier_map.get(supplier)
        if not code:errors.append('MISSING_MATERIAL_CODE')
        elif not material:review.append('MATERIAL_NOT_APPROVED')
        if not supplier:errors.append('MISSING_SUPPLIER')
        elif not sid:review.append('SUPPLIER_NOT_APPROVED')
        if not r.get('source') or not r.get('sheet') or not r.get('source_cells'):
            review.append('SOURCE_TRACE_INCOMPLETE')
        p=parse_decimal(r.get('unit_price_std'))
        q=parse_decimal(r.get('quantity_std'))
        if r.get('unit_price_std') is not None:
            if p is None or p<=0:errors.append('INVALID_PRICE')
            if r.get('currency_std') not in ('EUR','USD','TRY'):review.append('UNKNOWN_CURRENCY')
            if r.get('price_unit_std')!='PCS':review.append('UNIT_NOT_PCS')
            effective=r.get('effective_date_std')
            if not effective:review.append('MISSING_EFFECTIVE_DATE')
            elif comparison_date:
                try:
                    if date.fromisoformat(str(effective))>comparison_date:review.append('FUTURE_PRICE')
                except ValueError:errors.append('INVALID_EFFECTIVE_DATE')
        if r.get('quantity_std') is not None and q is None:errors.append('INVALID_VOLUME')
        if r.get('quantity_kind')=='EAU_QUOTE' and q is not None and q<0:errors.append('NEGATIVE_EAU')
        if r.get('quantity_kind') in ('NET_PURCHASE_MONTHLY','NET_PURCHASE_ANNUAL_PIVOT') and r.get('year_std') is None:review.append('MISSING_VOLUME_YEAR')
        fingerprint=(r.get('source'),r.get('sheet'),r.get('block'),r.get('row'),str(r.get('source_cells')),str(p),str(q))
        if fingerprint in seen:review.append('DUPLICATE_SOURCE_RECORD')
        seen.add(fingerprint)
        status='REJECTED' if errors else 'REVIEW REQUIRED' if review else 'VERIFIED'
        r.update(quality_status=status,quality_reasons=errors+review,canonical_material_id=material,canonical_supplier_id=sid)
        results.append(r)
        for reason in errors+review:issues.append({'record':index,'reason':reason,'source':r.get('source'),'sheet':r.get('sheet'),'cells':r.get('source_cells')})
    return results,issues
