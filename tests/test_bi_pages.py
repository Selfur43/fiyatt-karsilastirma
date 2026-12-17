from business_intelligence import as_table,kpis,filtered_results

def test_empty_bi_no_invented_values():
 assert kpis(as_table([]))['materials']==0
 assert filtered_results([]).empty

def test_supplier_filter_keeps_other_data_unchanged():
 rows=[{'material':'M1','alternative_supplier':'A','year':2026},{'material':'M2','alternative_supplier':'B','year':2026}]
 assert len(filtered_results(rows,suppliers=['A']))==1
 assert len(rows)==2
