from decimal import Decimal
from business_intelligence import as_table,filtered_results,kpis,supplier_summary,material_summary,quality_summary

def row(code='M1',supplier='B',volume='100',old='15',new='12'):
 q=Decimal(volume);p=Decimal(old);n=Decimal(new)
 return {'material':code,'current_supplier':'A','alternative_supplier':supplier,'year':2026,
 'annual_volume':q,'volume_status':'PROJECTED_COMPLETE','current_eur_per_pc':p,'alternative_eur_per_pc':n,
 'difference_eur_per_pc':p-n,'difference_pct':(p-n)/p*100,'annual_potential_saving_eur':(p-n)*q,
 'alternative_tool_cost_eur':None,'first_year_net_eur':None,'current_source':'current.xlsx','current_cell':'A1',
 'alternative_source':'alternative.xlsx','alternative_cell':'B2','status':'POTENTIAL_NOT_REALIZED'}

def test_empty():
 assert kpis(as_table([],['material']))['materials']==0
 assert supplier_summary(as_table([])).empty

def test_filters_are_applied():
 records=[row('M1','B'),row('M2','C')]
 assert len(filtered_results(records,materials=['M1']))==1
 assert len(filtered_results(records,suppliers=['C']))==1
 assert len(filtered_results(records,years=[2025]))==0

def test_weighted_saving():
 df=as_table([row('M1','B','100','15','12'),row('M2','C','200','20','19')])
 m=kpis(df)
 assert m['potential_saving_eur']==Decimal('500')
 assert m['current_spend_eur']==Decimal('5500')
 assert m['weighted_saving_pct']==Decimal('500')/Decimal('5500')*100
 assert m['annual_volume']==Decimal('300')

def test_supplier_summary():
 df=as_table([row('M1','B'),row('M2','B','200'),row('M3','C')])
 summary=supplier_summary(df)
 assert summary.iloc[0]['alternative_supplier']=='B'
 assert summary.iloc[0]['materials']==2

def test_negative_savings_not_hidden():
 df=as_table([row('M1','B','100','10','12')])
 m=kpis(df)
 assert m['potential_saving_eur']==Decimal('-200')
 assert m['negative_impact_eur']==Decimal('-200')
 assert m['positive_opportunity_eur']==0

def test_quality_counts_are_distinct():
 m=quality_summary([{'detected_types':['MONTHLY']},{'detected_types':[]}],[{},{}],
                   [{'standardization_status':'STANDARDIZED_UNVERIFIED'}],[{'identity_status':'VERIFIED'}],[{}])
 assert m['source_files']==2 and m['recognized_sources']==1 and m['commercial_review_events']==1
