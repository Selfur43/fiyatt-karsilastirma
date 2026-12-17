"""Stage 4: deterministic, auditable material/supplier identity matching.

Never equate code namespaces, supplier aliases, or similar names without explicit approval.
Candidate matches are distinct from verified identity matches and approved commercial prices.
"""
from __future__ import annotations
from collections import defaultdict
from typing import Iterable
from data_standardization import compact,material_code,supplier_name


def key(v):
    return str(v or '').strip().upper()


def load_approved_maps(rows:Iterable[dict],kind:str):
    """Expected columns: source_value,canonical_id,approved.
    Returns mapping and issues. Conflicts and nonapproved rows never enter mapping.
    """
    valid={};issues=[];seen=defaultdict(set)
    for n,row in enumerate(rows,2):
        source=material_code(row.get('source_value')) if kind=='material' else supplier_name(row.get('source_value'))
        canonical=material_code(row.get('canonical_id')) if kind=='material' else supplier_name(row.get('canonical_id'))
        approved=key(row.get('approved')) in {'YES','TRUE','1','EVET','APPROVED','ONAYLI'}
        if not source or not canonical:
            issues.append({'row':n,'type':kind,'reason':'MISSING_MAPPING_VALUE','source_value':source});continue
        if not approved:
            issues.append({'row':n,'type':kind,'reason':'UNAPPROVED_MAPPING','source_value':source});continue
        seen[key(source)].add(key(canonical))
    for source,targets in seen.items():
        if len(targets)>1:
            issues.append({'row':None,'type':kind,'reason':'CONFLICTING_MAPPING','source_value':source,'targets':sorted(targets)})
        else:valid[source]=next(iter(targets))
    return valid,issues


def _source_kind(row):
    return str(row.get('quantity_kind') or '')


def _identity(row,material_map,supplier_map):
    m=key(row.get('material_code_std'));s=key(row.get('supplier_std'))
    material=material_map.get(m)
    supplier=supplier_map.get(s)
    return material,supplier


def _trace(row):
    return {'source':row.get('source'),'sheet':row.get('sheet'),'row':row.get('row'),
            'source_cells':row.get('source_cells',{}),'block':row.get('block')}


def validate_matches(records:list[dict],material_map:dict,supplier_map:dict):
    """Returns (classified records, exact-key candidate pairs, review issues, identity summary).

    Identity is VERIFIED only with *both* approved master mappings.
    Matching the same text across two workbooks is a CANDIDATE, not approval.
    No monetary calculations or annualization are performed here.
    """
    classified=[];reviews=[];groups=defaultdict(list);material_names=defaultdict(set)
    for i,raw in enumerate(records):
        row=dict(raw)
        material,supplier=_identity(row,material_map,supplier_map)
        reasons=list(row.get('standardization_issues') or [])
        row['canonical_material_id']=material
        row['canonical_supplier_id']=supplier
        row['identity_status']='VERIFIED' if material and supplier and not reasons else 'REVIEW_REQUIRED'
        if not material:reasons.append('MATERIAL_MAPPING_NOT_APPROVED')
        if not supplier:reasons.append('SUPPLIER_MAPPING_NOT_APPROVED')
        row['matching_issues']=sorted(set(reasons))
        row['record_id']=i+1
        classified.append(row)
        if reasons:
            reviews.append({'record_id':i+1,'material_code':row.get('material_code_std'),'supplier':row.get('supplier_std'),
                            'reason':', '.join(sorted(set(reasons))),**_trace(row)})
        if material and supplier and not reasons:
            groups[(material,supplier)].append(row)
            name=compact(row.get('material_name_std'))
            if name:material_names[material].add(name)
    for material,names in material_names.items():
        if len(names)>1:
            reviews.append({'record_id':None,'material_code':material,'supplier':'','reason':'MATERIAL_DESCRIPTION_CONFLICT',
                            'source':'CROSS_SOURCE','sheet':'','row':None,'source_cells':{},'block':''})
    pairs=[];summaries=[]
    for (material,supplier),items in groups.items():
        prices=[x for x in items if x.get('unit_price_std') is not None]
        actuals=[x for x in items if _source_kind(x) in {'NET_PURCHASE_MONTHLY','NET_PURCHASE_ANNUAL_PIVOT'}]
        quotes=[x for x in items if _source_kind(x)=='EAU_QUOTE']
        # A quote forecast never substitutes actual purchase quantity.
        for p in prices:
            for v in actuals:
                pairs.append({'canonical_material_id':material,'canonical_supplier_id':supplier,
                              'price_record_id':p['record_id'],'volume_record_id':v['record_id'],
                              'price_source':_trace(p),'volume_source':_trace(v),
                              'status':'IDENTITY_VERIFIED_COMMERCIAL_REVIEW',
                              'checks_pending':['PRICE_CURRENCY','PRICE_UNIT','PRICE_EFFECTIVE_DATE','VOLUME_YEAR','DUPLICATE_OFFER']})
        distinct_prices={(str(p.get('unit_price_std')),str(p.get('currency_std')),str(p.get('price_unit_std')),str(p.get('effective_date_std'))) for p in prices}
        if len(distinct_prices)>1:
            reviews.append({'record_id':None,'material_code':material,'supplier':supplier,'reason':'MULTIPLE_DISTINCT_PRICES',
                            'source':'CROSS_SOURCE','sheet':'','row':None,'source_cells':{},'block':''})
        summaries.append({'canonical_material_id':material,'canonical_supplier_id':supplier,'records':len(items),
                          'price_records':len(prices),'actual_volume_records':len(actuals),'eau_records':len(quotes),
                          'distinct_price_offers':len(distinct_prices),'pair_candidates':len(prices)*len(actuals)})
    return classified,pairs,reviews,summaries


def suggest_candidates(records:list[dict],material_map:dict,supplier_map:dict):
    """Nonbinding suggestions for missing mappings, never auto-approved."""
    materials={};suppliers={}
    for r in records:
        m=key(r.get('material_code_std'));s=key(r.get('supplier_std'))
        if m and m not in material_map:materials[m]=r.get('material_name_std') or ''
        if s and s not in supplier_map:suppliers[s]=r.get('supplier_std')
    return ([{'source_value':m,'description':n,'canonical_id':'','approved':'NO'} for m,n in sorted(materials.items())],
            [{'source_value':s,'canonical_id':'','approved':'NO'} for s in sorted(suppliers)])
