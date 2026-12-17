from decimal import Decimal
from data_standardization import *

def base(**kw):
    return dict(source='a.xlsx',sheet='Sheet1',row=2,source_cells={'material_code':'A2'},material_code='001-ABC',material_name='  Outer  Ring ',supplier=' ABC   Ltd. ',currency='EUR',price_unit='ADET',period='Şubat',year=2026,unit_price='12,50',quantity=20,quantity_kind='EAU_QUOTE',tool_cost=None,effective_date='16.12.2026')|kw

def test_identity_preserved():
    r,problems=normalize_record(base())
    assert r['material_code_std']=='001-ABC' and r['supplier_std']=='ABC Ltd.'
    assert r['supplier_search_key']=='ABCLTD' and not problems

def test_prices_and_units():
    r,_=normalize_record(base(currency='€',price_unit='pcs',unit_price='1.234,50'))
    assert r['currency_std']=='EUR' and r['price_unit_std']=='PCS' and r['unit_price_std']==Decimal('1234.50')

def test_unknown_currency_is_review():
    r,issues=normalize_record(base(currency='UNKNOWN'))
    assert r['currency_std'] is None and 'UNKNOWN_CURRENCY' in issues

def test_different_supplier_names_not_auto_merged():
    a,_=normalize_record(base(supplier='ABC Ltd.'))
    b,_=normalize_record(base(supplier='ABC Automotive'))
    assert a['supplier_std']!=b['supplier_std']

def test_month_and_date():
    r,_=normalize_record(base(period='Şubat',effective_date='2026-12-16'))
    assert r['month_std']==2 and r['effective_date_std']=='2026-12-16'

def test_negative_net_purchase_retained():
    r,issues=normalize_record(base(quantity=-10,quantity_kind='NET_PURCHASE_MONTHLY'))
    assert r['quantity_std']==Decimal('-10') and 'NEGATIVE_EAU' not in issues

def test_name_conflict_flagged():
    a=base(material_name='Outer');b=base(material_name='Inner')
    rows,issues=standardize_records([a,b])
    assert any(i['reason']=='MATERIAL_NAME_CONFLICT' for i in issues)
    assert len(rows)==2

def test_missing_identity_review():
    r,issues=normalize_record(base(material_code='',supplier=''))
    assert 'MISSING_MATERIAL_CODE' in issues and 'MISSING_SUPPLIER' in issues
