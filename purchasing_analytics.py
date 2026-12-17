"""Stage 5: conservative, auditable purchasing comparisons.

Inputs must have approved canonical material/supplier IDs from Stage 4.
No inferred current supplier, FX rates, unit conversions, or price validity.
"""
from __future__ import annotations
from collections import defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Iterable

from data_standardization import parse_decimal


def dec(v):
    return parse_decimal(v)


def as_date(v):
    if isinstance(v,datetime):return v.date()
    if isinstance(v,date):return v
    if isinstance(v,str) and v:
        try:return date.fromisoformat(v)
        except ValueError:return None
    return None


def fx_rates(rows:Iterable[dict],comparison_date:date):
    """CSV: currency,rate_to_eur,rate_date,approved. Rate is EUR per 1 currency.

    Rates must be dated and approved for the exact comparison date.
    """
    rates={'EUR':Decimal('1')};issues=[];seen=defaultdict(set)
    for i,r in enumerate(rows,2):
        cur=str(r.get('currency') or '').strip().upper()
        approved=str(r.get('approved') or '').strip().upper() in {'YES','EVET','TRUE','1','APPROVED'}
        d=as_date(r.get('rate_date'))
        amount=dec(r.get('rate_to_eur'))
        if cur not in {'USD','TRY','EUR'} or not approved or d!=comparison_date or amount is None or amount<=0:
            issues.append({'type':'FX','row':i,'reason':'INVALID_OR_UNAPPROVED_RATE','currency':cur});continue
        if cur=='EUR' and amount!=1:
            issues.append({'type':'FX','row':i,'reason':'EUR_RATE_MUST_EQUAL_ONE','currency':cur});continue
        seen[cur].add(amount)
    for cur,values in seen.items():
        if len(values)!=1:
            issues.append({'type':'FX','row':None,'reason':'CONFLICTING_RATES','currency':cur})
        else:rates[cur]=next(iter(values))
    return rates,issues


def annual_volumes(rows:list[dict],comparison_date:date,selected_year:int,projection:bool=True):
    """Monthly detail is primary; pivot is fallback only for an entire material/supplier/year.

    Signed net purchase is preserved. Missing months produce a warning, not a hidden assumption.
    """
    groups=defaultdict(list);issues=[]
    for r in rows:
        if r.get('identity_status')!='VERIFIED':continue
        kind=r.get('quantity_kind')
        if kind not in {'NET_PURCHASE_MONTHLY','NET_PURCHASE_ANNUAL_PIVOT'}:continue
        y=r.get('year_std');q=dec(r.get('quantity_std'))
        if y!=selected_year or q is None:continue
        key=(r['canonical_material_id'],r['canonical_supplier_id'])
        groups[key].append(r)
    output=[]
    for (material,supplier),items in groups.items():
        monthly=[r for r in items if r.get('quantity_kind')=='NET_PURCHASE_MONTHLY']
        chosen=monthly if monthly else [r for r in items if r.get('quantity_kind')=='NET_PURCHASE_ANNUAL_PIVOT']
        kind='MONTHLY' if monthly else 'PIVOT'
        # Exact duplicate source/cell is not counted twice; other repeated entries remain visible.
        unique={}
        for r in chosen:
            key=(r.get('source'),r.get('sheet'),str(r.get('source_cells',{}).get('quantity')),str(r.get('quantity_std')))
            unique[key]=r
        chosen=list(unique.values())
        if not chosen:continue
        if kind=='PIVOT' and len(chosen)>1:
            issues.append({'type':'VOLUME','material':material,'supplier':supplier,'reason':'MULTIPLE_PIVOT_VALUES','detail':'Ambiguous annual total; no comparison'})
            continue
        actual=sum((dec(r['quantity_std']) for r in chosen),Decimal('0'))
        observed={r.get('month_std') for r in chosen if r.get('month_std') is not None}
        status='HISTORICAL_ACTUAL';qty=actual
        if selected_year==comparison_date.year:
            if kind=='MONTHLY' and projection:
                completed=comparison_date.month-1
                if completed<1:
                    issues.append({'type':'VOLUME','material':material,'supplier':supplier,'reason':'NO_COMPLETED_MONTH','detail':''});continue
                if any(m>completed for m in observed):
                    issues.append({'type':'VOLUME','material':material,'supplier':supplier,'reason':'FUTURE_MONTH_PRESENT','detail':'Current year contains current/future month'});continue
                qty=actual*Decimal('12')/Decimal(completed)
                status='PROJECTED_COMPLETE' if observed==set(range(1,completed+1)) else 'PROJECTED_GAPS_REVIEW'
                if status!='PROJECTED_COMPLETE':
                    issues.append({'type':'VOLUME','material':material,'supplier':supplier,'reason':'MISSING_MONTHS','detail':f'Observed={sorted(observed)}; expected=1..{completed}'})
            else:
                status='CURRENT_YEAR_ACTUAL_NOT_PROJECTED'
        if qty<=0:
            issues.append({'type':'VOLUME','material':material,'supplier':supplier,'reason':'NONPOSITIVE_VOLUME','detail':str(qty)});continue
        output.append({'material':material,'supplier':supplier,'year':selected_year,'actual':actual,'annual_volume':qty,
                       'volume_status':status,'months':sorted(observed),'source_refs':[{'source':r.get('source'),'sheet':r.get('sheet'),'cell':r.get('source_cells',{}).get('quantity')} for r in chosen]})
    return output,issues


def valid_offers(rows:list[dict],rates:dict,comparison_date:date,assumed_currency:dict|None=None,assumed_unit:dict|None=None):
    """Validate offers and convert EUR using approved rates.

    Ambiguous multiple prices are not silently selected. No tooling cost is folded into unit price.
    """
    assumed_currency=assumed_currency or {};assumed_unit=assumed_unit or {}
    offers=[];issues=[]
    for r in rows:
        if r.get('identity_status')!='VERIFIED' or r.get('unit_price_std') is None:continue
        material=r['canonical_material_id'];supplier=r['canonical_supplier_id']
        price=dec(r['unit_price_std']);cur=r.get('currency_std') or assumed_currency.get(r.get('source'))
        unit=r.get('price_unit_std') or assumed_unit.get(r.get('source'))
        effective=as_date(r.get('effective_date_std'))
        reasons=[]
        if price is None or price<=0:reasons.append('INVALID_PRICE')
        if cur not in rates:reasons.append('MISSING_APPROVED_FX')
        if unit!='PCS':reasons.append('UNIT_NOT_PCS')
        if effective and effective>comparison_date:reasons.append('FUTURE_EFFECTIVE_DATE')
        # Missing effective date is a commercial review blocker, not an inferred active price.
        if effective is None:reasons.append('MISSING_EFFECTIVE_DATE')
        if reasons:
            issues.append({'type':'PRICE','material':material,'supplier':supplier,'reason':','.join(reasons),'source':r.get('source'),'cell':r.get('source_cells',{}).get('unit_price')});continue
        converted=price*rates[cur]
        offers.append({'material':material,'supplier':supplier,'price_eur':converted,'original_price':price,'currency':cur,'effective':effective,
                       'tool_cost':dec(r.get('tool_cost_std')),'source':r.get('source'),'sheet':r.get('sheet'),'cell':r.get('source_cells',{}).get('unit_price')})
    # Deduplicate only identical source-cell records; distinct effective offers are not silently chosen.
    unique={}
    for r in offers:unique[(r['material'],r['supplier'],r['source'],r['sheet'],r['cell'])]=r
    offers=list(unique.values())
    accepted=[]
    groups=defaultdict(list)
    for r in offers:groups[(r['material'],r['supplier'])].append(r)
    for (material,supplier),items in groups.items():
        distinct={(r['price_eur'],r['effective']) for r in items}
        if len(distinct)>1:
            issues.append({'type':'PRICE','material':material,'supplier':supplier,'reason':'MULTIPLE_VALID_OFFERS','detail':f'{len(distinct)} different offers; needs approved selection'});continue
        accepted.append(items[0])
    return accepted,issues


def compare(rows:list[dict],material_map:dict,supplier_map:dict,incumbents:dict,fx_rows:list[dict],comparison_date:date,selected_year:int,
            projection:bool=True,allow_incomplete_months:bool=False):
    """Stage 5 orchestration. Returns comparison, volumes, offers, and review queue.

    Incumbents: {canonical_material_id: canonical_supplier_id}, explicitly approved by user.
    """
    from matching_validation import validate_matches
    classified,_,identity_reviews,_=validate_matches(rows,material_map,supplier_map)
    rates,rate_issues=fx_rates(fx_rows,comparison_date)
    volumes,volume_issues=annual_volumes(classified,comparison_date,selected_year,projection)
    offers,price_issues=valid_offers(classified,rates,comparison_date)
    offer_map={(x['material'],x['supplier']):x for x in offers}
    volumes_by_material=defaultdict(list)
    for v in volumes:volumes_by_material[v['material']].append(v)
    output=[];review=[]
    for material,group in volumes_by_material.items():
        current=incumbents.get(material)
        if not current:
            review.append({'type':'COMPARISON','material':material,'reason':'CURRENT_SUPPLIER_NOT_APPROVED'});continue
        # For multi-incumbent sourcing, compare each incumbent's own volume separately.
        for v in group:
            if v['supplier']!=current:continue
            if v['volume_status']=='PROJECTED_GAPS_REVIEW' and not allow_incomplete_months:
                review.append({'type':'COMPARISON','material':material,'reason':'INCOMPLETE_MONTHS_NOT_APPROVED'});continue
            old=offer_map.get((material,current))
            if old is None:
                review.append({'type':'COMPARISON','material':material,'reason':'CURRENT_PRICE_NOT_VERIFIED'});continue
            alts=[x for x in offers if x['material']==material and x['supplier']!=current]
            if not alts:
                review.append({'type':'COMPARISON','material':material,'reason':'NO_VERIFIED_ALTERNATIVE'});continue
            best=min(alts,key=lambda x:(x['price_eur'],x['supplier']))
            delta=old['price_eur']-best['price_eur']
            saving=delta*v['annual_volume']
            tooling=best['tool_cost']
            output.append({'material':material,'current_supplier':current,'alternative_supplier':best['supplier'],
                           'year':selected_year,'annual_volume':v['annual_volume'],'volume_status':v['volume_status'],
                           'current_eur_per_pc':old['price_eur'],'alternative_eur_per_pc':best['price_eur'],
                           'difference_eur_per_pc':delta,'difference_pct':delta/old['price_eur']*Decimal('100'),
                           'annual_potential_saving_eur':saving,'alternative_tool_cost_eur':tooling,
                           'first_year_net_eur':saving-tooling if tooling is not None else None,
                           'current_source':old['source'],'current_cell':old['cell'],
                           'alternative_source':best['source'],'alternative_cell':best['cell'],
                           'volume_sources':v['source_refs'],'status':'POTENTIAL_NOT_REALIZED'})
    return output,volumes,offers,identity_reviews+rate_issues+volume_issues+price_issues+review
