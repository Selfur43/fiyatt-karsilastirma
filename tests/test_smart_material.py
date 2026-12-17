from smart_material import build_material_master,match_material,name_suggestions

def master():return [{'canonical_id':'P1','material_code':'MAT-1001','sap_code':'SAP-1','drawing_number':'DR-1','material_name':'Outer Ring','material_class':'Steel','approved':'YES'}]

def test_approved_aliases():
 aliases,catalog,issues=build_material_master(master())
 assert aliases['MAT-1001']==aliases['SAP-1']==aliases['DR-1']=='P1'
 assert match_material('SAP-1','Outer Ring','Steel',aliases,catalog)['status']=='VERIFIED'

def test_lookalike_codes_not_merged():
 aliases,catalog,_=build_material_master(master())
 result=match_material('MAT-100I','Outer Ring','Steel',aliases,catalog)
 assert result['status']=='CANDIDATE_ONLY' and result['canonical_id'] is None

def test_name_similarity_manual_only():
 _,catalog,_=build_material_master(master())
 result=name_suggestions('Outer Rng','Steel',catalog)
 assert result and result[0]['status']=='MANUAL_REVIEW'

def test_conflicting_code_rejected():
 rows=master()+[{'canonical_id':'P2','material_code':'MAT-1001','material_name':'Inner Ring','material_class':'Steel','approved':'YES'}]
 aliases,catalog,issues=build_material_master(rows)
 assert 'MAT-1001' not in aliases and any(i['reason']=='CODE_COLLISION' for i in issues)

def test_name_conflict_blocks_approved_alias():
 aliases,catalog,_=build_material_master(master())
 assert match_material('DR-1','Inner Ring','Steel',aliases,catalog)['status']=='REVIEW_REQUIRED'
