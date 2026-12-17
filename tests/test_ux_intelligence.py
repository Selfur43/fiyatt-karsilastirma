from ux_intelligence import search_materials,filter_records,source_trace,excel_report

def test_search_is_suggestion_only():
 r=search_materials([{'material_code_std':'MAT-1001','material_name_std':'Outer Ring'}],'MAT-100I')
 assert r and r[0]['status']=='SEARCH_SUGGESTION_ONLY'

def test_multi_filter():
 rows=[{'supplier_std':'A','year_std':2026,'currency_std':'EUR'},{'supplier_std':'B','year_std':2026,'currency_std':'USD'}]
 assert len(filter_records(rows,supplier=['A'],year=[2026],currency=['EUR']))==1

def test_source_trace():
 assert source_trace({'source':'a.xlsx','sheet':'Sheet1','source_cells':{'unit_price':'H245'}})[0]['cell']=='H245'

def test_report_bytes():
 assert excel_report([],[],[],[],[])[:2]==b'PK'
