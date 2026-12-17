from matching_validation import load_approved_maps,validate_matches,suggest_candidates

def rec(code='M1',supplier='A',kind='EAU_QUOTE',price=None,qty=None,source='x.xlsx'):
 return dict(material_code_std=code,material_name_std='Outer',supplier_std=supplier,quantity_kind=kind,
             unit_price_std=price,quantity_std=qty,currency_std='EUR',price_unit_std='PCS',effective_date_std=None,
             standardization_issues=[],source=source,sheet='S',row=2,source_cells={'unit_price':'E2'},block='B')

def test_no_automatic_identity():
 rows,pairs,issues,summary=validate_matches([rec(price=12),rec(kind='NET_PURCHASE_MONTHLY',qty=100)],{}, {})
 assert not pairs and all(r['identity_status']=='REVIEW_REQUIRED' for r in rows)

def test_verified_pair():
 rows,pairs,issues,summary=validate_matches([rec(price=12),rec(kind='NET_PURCHASE_MONTHLY',qty=100,source='v.xlsx')],{'M1':'CAN1'},{'A':'SUP1'})
 assert len(pairs)==1 and pairs[0]['canonical_material_id']=='CAN1'
 assert pairs[0]['status']=='IDENTITY_VERIFIED_COMMERCIAL_REVIEW'
 assert pairs[0]['volume_source']['source']=='v.xlsx'

def test_different_suppliers_not_crossed():
 rows,pairs,issues,summary=validate_matches([rec(supplier='A',price=12),rec(supplier='B',kind='NET_PURCHASE_MONTHLY',qty=100)],{'M1':'CAN1'},{'A':'SUP1','B':'SUP2'})
 assert not pairs

def test_eau_not_actual():
 rows,pairs,issues,summary=validate_matches([rec(price=12),rec(kind='EAU_QUOTE',qty=100)],{'M1':'CAN1'},{'A':'SUP1'})
 assert not pairs and summary[0]['eau_records']==2

def test_conflicting_approved_mapping_rejected():
 mapping,issues=load_approved_maps([{'source_value':'M1','canonical_id':'A','approved':'YES'},{'source_value':'M1','canonical_id':'B','approved':'YES'}],'material')
 assert 'M1' not in mapping and any(x['reason']=='CONFLICTING_MAPPING' for x in issues)

def test_unapproved_not_used():
 mapping,issues=load_approved_maps([{'source_value':'M1','canonical_id':'A','approved':'NO'}],'material')
 assert not mapping and any(x['reason']=='UNAPPROVED_MAPPING' for x in issues)

def test_distinct_price_conflict():
 rows,pairs,issues,summary=validate_matches([rec(price=12),rec(price=11)],{'M1':'CAN1'},{'A':'SUP1'})
 assert any(x['reason']=='MULTIPLE_DISTINCT_PRICES' for x in issues)

def test_suggestions_are_unapproved():
 m,s=suggest_candidates([rec()],{}, {})
 assert m[0]['approved']=='NO' and s[0]['approved']=='NO'
