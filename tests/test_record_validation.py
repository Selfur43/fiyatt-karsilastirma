from datetime import date
from record_validation import validate_records,summary

def sample(**kwargs):
    x={'material_code_std':'M1','material_name_std':'Outer','supplier_std':'A','unit_price_std':12.5,
       'currency_std':'EUR','price_unit_std':'PCS','effective_date_std':'2026-01-01',
       'source':'price.xlsx','sheet':'Sheet1','block':'PRICE','row':2,
       'source_cells':{'material_code':'A2','supplier':'C2','unit_price':'D2'}}
    return x|kwargs

def run(rows):return validate_records(rows,{'M1':'PART1'},{'A':'SUP1'},date(2026,12,16),{'PART1':'Outer'})

def test_verified():
    rows,audit=run([sample()]);assert rows[0]['quality_status']=='VERIFIED' and not audit

def test_missing_supplier_rejected():
    rows,audit=run([sample(supplier_std='')]);assert rows[0]['quality_status']=='REJECTED'

def test_wrong_name_review():
    rows,audit=run([sample(material_name_std='Inner')]);assert rows[0]['quality_status']=='REVIEW REQUIRED'

def test_currency_and_unit_review():
    rows,audit=run([sample(currency_std='UNKNOWN',price_unit_std='KG')]);assert {'CURRENCY_UNKNOWN','PRICE_UNIT_NOT_PCS'}<=set(rows[0]['quality_reasons'])

def test_future_effective_date_review():
    rows,audit=run([sample(effective_date_std='2027-01-01')]);assert 'EFFECT_DATE_IN_FUTURE' in rows[0]['quality_reasons']

def test_price_source_cell_required():
    rows,audit=run([sample(source_cells={'material_code':'A2'})]);assert 'PRICE_CELL_MISSING' in rows[0]['quality_reasons']

def test_duplicate_all_rows_flagged():
    rows,audit=run([sample(),sample()]);assert all('DUPLICATE_SOURCE_LOCATION' in x['quality_reasons'] for x in rows)

def test_different_offers_flagged():
    rows,audit=run([sample(),sample(row=3,unit_price_std=11,source_cells={'unit_price':'D3'})]);assert all('CONFLICTING_OFFERS' in x['quality_reasons'] for x in rows)

def test_net_purchase_negative_allowed():
    x=sample(unit_price_std=None,quantity_std=-10,quantity_kind='NET_PURCHASE_MONTHLY',year_std=2026,month_std=2,source_cells={'quantity':'E2'})
    rows,audit=run([x]);assert rows[0]['quality_status']=='VERIFIED'

def test_eau_not_actual():
    x=sample(unit_price_std=None,quantity_std=100,quantity_kind='EAU_QUOTE',source_cells={'quantity':'E2'})
    rows,audit=run([x]);assert 'EAU_NOT_ACTUAL_VOLUME' in rows[0]['quality_reasons']

def test_summary():
    rows,audit=run([sample(),sample(supplier_std='',row=3,source_cells={'unit_price':'D3'})]);s=summary(rows,audit)
    assert (s['total'],s['verified'],s['rejected'])==(2,1,1)
