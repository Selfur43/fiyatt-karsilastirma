"""V18 price-comparison ledger. Strict, Decimal-based, supplier-specific."""
from collections import defaultdict
from decimal import Decimal
from data_standardization import parse_decimal


def calculate_comparison(offers, volumes, incumbents, allocations=None):
    """Offers: validated EUR/PCS, volumes: validated annual quantities.
    incumbents maps material -> current supplier or list of suppliers.
    allocations optionally maps (material,supplier) -> approved allocation quantity.
    Does not pick a current supplier, invent FX, or sum overlapping volume sources.
    """
    allocations=allocations or {}
    problems=[];results=[]
    offer_groups=defaultdict(list)
    for offer in offers:
        mat=offer.get('material');sup=offer.get('supplier');price=parse_decimal(offer.get('price_eur'))
        if not mat or not sup or price is None or price<=0:
            problems.append({'material':mat,'supplier':sup,'reason':'INVALID_EUR_UNIT_PRICE'});continue
        offer_groups[(mat,sup)].append(offer)
    unique={}
    for key,items in offer_groups.items():
        distinct={(str(x.get('price_eur')),str(x.get('effective'))) for x in items}
        if len(distinct)!=1:
            problems.append({'material':key[0],'supplier':key[1],'reason':'AMBIGUOUS_VALID_OFFERS'});continue
        unique[key]=items[0]
    volume_groups=defaultdict(list)
    for v in volumes:
        mat=v.get('material');sup=v.get('supplier');qty=parse_decimal(v.get('annual_volume'))
        if not mat or not sup or qty is None or qty<=0:
            problems.append({'material':mat,'supplier':sup,'reason':'INVALID_ANNUAL_VOLUME'});continue
        if v.get('volume_status')=='PROJECTED_GAPS_REVIEW':
            problems.append({'material':mat,'supplier':sup,'reason':'INCOMPLETE_MONTHS_NOT_APPROVED'});continue
        volume_groups[(mat,sup)].append(v)
    for mat,selection in incumbents.items():
        suppliers=[selection] if isinstance(selection,str) else list(selection)
        if not suppliers:
            problems.append({'material':mat,'reason':'NO_CURRENT_SUPPLIER'});continue
        for current in suppliers:
            old=unique.get((mat,current))
            if old is None:
                problems.append({'material':mat,'supplier':current,'reason':'CURRENT_PRICE_NOT_VERIFIED'});continue
            qty_records=volume_groups.get((mat,current),[])
            if len(qty_records)!=1 and (mat,current) not in allocations:
                problems.append({'material':mat,'supplier':current,'reason':'VOLUME_ALLOCATION_AMBIGUOUS'});continue
            qty=parse_decimal(allocations[(mat,current)]) if (mat,current) in allocations else parse_decimal(qty_records[0]['annual_volume'])
            if qty is None or qty<=0:
                problems.append({'material':mat,'supplier':current,'reason':'INVALID_ALLOCATION'});continue
            alternatives=[x for (m,s),x in unique.items() if m==mat and s!=current]
            if not alternatives:
                problems.append({'material':mat,'supplier':current,'reason':'NO_VERIFIED_ALTERNATIVE'});continue
            p_old=parse_decimal(old['price_eur'])
            for alt in alternatives:
                p_new=parse_decimal(alt['price_eur']);delta=p_old-p_new
                tooling=parse_decimal(alt.get('tool_cost'))
                results.append({'material':mat,'current_supplier':current,'alternative_supplier':alt['supplier'],
                    'annual_volume':qty,'current_eur_per_pc':p_old,'alternative_eur_per_pc':p_new,
                    'current_annual_cost_eur':p_old*qty,'alternative_annual_cost_eur':p_new*qty,
                    'difference_eur_per_pc':delta,'difference_pct':delta/p_old*Decimal('100'),
                    'annual_potential_saving_eur':delta*qty,'tooling_cost_eur':tooling,
                    'first_year_net_eur':delta*qty-tooling if tooling is not None else None,
                    'current_source':old.get('source'),'current_cell':old.get('cell'),
                    'alternative_source':alt.get('source'),'alternative_cell':alt.get('cell'),
                    'status':'POTENTIAL_NOT_REALIZED'})
    return results,problems


def best_alternatives(results):
    """One best alternative per material AND incumbent; never collapse split sourcing."""
    chosen={}
    for row in results:
        key=(row['material'],row['current_supplier'])
        if key not in chosen or (row['alternative_eur_per_pc'],row['alternative_supplier'])<(chosen[key]['alternative_eur_per_pc'],chosen[key]['alternative_supplier']):
            chosen[key]=row
    return list(chosen.values())
