from supplier_quality import build_supplier_master,quality_gate
from datetime import date

def test_aliases_approved_only():
 mapping,issues=build_supplier_master([{'source_value':'ABC Ltd.','supplier_id':'SUP1','approved':'YES'},{'source_value':'ABC Automotive','supplier_id':'SUP1','approved':'NO'}])
 assert mapping=={'ABC LTD.':'SUP1'}

def test_supplier_collision():
 mapping,issues=build_supplier_master([{'source_value':'ABC','supplier_id':'S1','approved':'YES'},{'source_value':'ABC','supplier_id':'S2','approved':'YES'}])
 assert not mapping and issues[0]['reason']=='SUPPLIER_ALIAS_COLLISION'

def test_quality_three_states():
 base=dict(material_code_std='M1',supplier_std='A',source='f.xlsx',sheet='S',source_cells={'unit_price':'D2'},unit_price_std=10,currency_std='EUR',price_unit_std='PCS',effective_date_std='2026-01-01')
 a,issues=quality_gate([base,{**base,'unit_price_std':-1},{**base,'currency_std':'UNKNOWN'}],{'M1':'P1'},{'A':'S1'},date(2026,12,16))
 assert [r['quality_status'] for r in a]==['VERIFIED','REJECTED','REVIEW REQUIRED']

def test_legal_name_conflict_quarantines_all_aliases():
    mapping,issues=build_supplier_master([
        {'source_value':'ABC Ltd.','supplier_id':'S1','legal_name':'ABC Limited','approved':'YES'},
        {'source_value':'ABC Automotive','supplier_id':'S1','legal_name':'XYZ Automotive','approved':'YES'}])
    assert mapping=={}
    assert any(x['reason']=='SUPPLIER_LEGAL_NAME_CONFLICT' for x in issues)

def test_same_legal_entity_approved_aliases():
    mapping,issues=build_supplier_master([
        {'source_value':'ABC Ltd.','supplier_id':'S1','legal_name':'ABC Limited','approved':'YES'},
        {'source_value':'ABC','supplier_id':'S1','legal_name':'ABC Limited','approved':'YES'}])
    assert mapping['ABC LTD.']==mapping['ABC']=='S1'
