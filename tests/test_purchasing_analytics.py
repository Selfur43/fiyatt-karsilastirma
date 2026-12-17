from datetime import date
from decimal import Decimal
from purchasing_analytics import fx_rates,annual_volumes,valid_offers,compare

def row(kind=None,price=None,qty=None,month=None,supplier='A',currency='EUR',effective='2026-01-01',source='price.xlsx'):
 return {'material_code_std':'M1','supplier_std':supplier,'material_name_std':'Outer','standardization_issues':[],
         'quantity_kind':kind,'unit_price_std':Decimal(str(price)) if price is not None else None,
         'quantity_std':Decimal(str(qty)) if qty is not None else None,'year_std':2026 if kind else None,'month_std':month,
         'currency_std':currency,'price_unit_std':'PCS','effective_date_std':effective,'tool_cost_std':None,
         'source':source,'sheet':'Sheet1','row':2,'source_cells':{'unit_price':'E2','quantity':f'F{month or 2}'}}

def fx():return [{'currency':'USD','rate_to_eur':'0.90','rate_date':'2026-12-16','approved':'YES'}]

def test_fx_requires_approval_and_date():
 rates,issues=fx_rates(fx()+[{'currency':'TRY','rate_to_eur':'0.02','rate_date':'2026-12-15','approved':'YES'}],date(2026,12,16))
 assert rates['USD']==Decimal('.90') and 'TRY' not in rates and issues

def test_monthly_forecast_december():
 from matching_validation import validate_matches
 data=[row(kind='NET_PURCHASE_MONTHLY',qty=100,month=i,source='vol.xlsx') for i in range(1,12)]
 classified,*_=validate_matches(data,{'M1':'PART1'},{'A':'SUP1'})
 result,issues=annual_volumes(classified,date(2026,12,16),2026)
 assert result[0]['actual']==1100 and result[0]['annual_volume']==Decimal('1200')
 assert result[0]['volume_status']=='PROJECTED_COMPLETE'

def test_missing_months_blocked():
 data=[row(kind='NET_PURCHASE_MONTHLY',qty=100,month=1,source='vol.xlsx'),row(price=15),row(price=12,supplier='B')]
 out,vol,offers,issues=compare(data,{'M1':'PART1'},{'A':'SUP1','B':'SUP2'},{'PART1':'SUP1'},[],date(2026,12,16),2026)
 assert out==[] and any(x.get('reason')=='INCOMPLETE_MONTHS_NOT_APPROVED' for x in issues)

def test_currency_conversion_and_saving():
 data=[row(kind='NET_PURCHASE_MONTHLY',qty=100,month=i,source='vol.xlsx') for i in range(1,12)]
 data += [row(price=15),row(price=10,supplier='B',currency='USD',source='alt.xlsx')]
 out,vol,offers,issues=compare(data,{'M1':'PART1'},{'A':'SUP1','B':'SUP2'},{'PART1':'SUP1'},fx(),date(2026,12,16),2026)
 assert len(out)==1
 assert out[0]['alternative_eur_per_pc']==Decimal('9.00')
 assert out[0]['annual_potential_saving_eur']==Decimal('7200.00')
 assert out[0]['difference_pct']==Decimal('40.00')

def test_unknown_currency_rejected():
 from matching_validation import validate_matches
 data=[row(price=12,currency=None)]
 classified,*_=validate_matches(data,{'M1':'PART1'},{'A':'SUP1'})
 offers,issues=valid_offers(classified,{'EUR':Decimal('1')},date(2026,12,16))
 assert not offers and any('MISSING_APPROVED_FX' in x['reason'] for x in issues)

def test_distinct_offers_not_selected_silently():
 from matching_validation import validate_matches
 data=[row(price=12,source='a.xlsx'),row(price=11,source='b.xlsx')]
 classified,*_=validate_matches(data,{'M1':'PART1'},{'A':'SUP1'})
 offers,issues=valid_offers(classified,{'EUR':Decimal('1')},date(2026,12,16))
 assert not offers and any(x['reason']=='MULTIPLE_VALID_OFFERS' for x in issues)

def test_no_incumbent_no_savings():
 data=[row(kind='NET_PURCHASE_MONTHLY',qty=100,month=i,source='vol.xlsx') for i in range(1,12)]
 data += [row(price=15),row(price=10,supplier='B')]
 out,*_=compare(data,{'M1':'PART1'},{'A':'SUP1','B':'SUP2'},{},[],date(2026,12,16),2026)
 assert not out

def test_historical_year_no_annualization():
 from matching_validation import validate_matches
 x=row(kind='NET_PURCHASE_ANNUAL_PIVOT',qty=500,source='pivot.xlsx');x['year_std']=2025
 classified,*_=validate_matches([x],{'M1':'PART1'},{'A':'SUP1'})
 result,_=annual_volumes(classified,date(2026,12,16),2025)
 assert result[0]['annual_volume']==500 and result[0]['volume_status']=='HISTORICAL_ACTUAL'
