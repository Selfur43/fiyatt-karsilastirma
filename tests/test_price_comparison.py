from decimal import Decimal
from price_comparison import calculate_comparison,best_alternatives

def offer(s,p):return {'material':'M1','supplier':s,'price_eur':Decimal(str(p)),'effective':'2026-01-01','source':s+'.xlsx','cell':'D2'}
def volume(s,q):return {'material':'M1','supplier':s,'annual_volume':Decimal(str(q)),'volume_status':'HISTORICAL_ACTUAL'}
def test_cost_saving_percentage():
 rows,issues=calculate_comparison([offer('A',15),offer('B',12.5)],[volume('A',25000)],{'M1':'A'})
 assert len(rows)==1 and rows[0]['current_annual_cost_eur']==Decimal('375000')
 assert rows[0]['alternative_annual_cost_eur']==Decimal('312500')
 assert rows[0]['annual_potential_saving_eur']==Decimal('62500')
 assert rows[0]['difference_pct']==Decimal('2.5')/Decimal('15')*100

def test_split_sourcing_not_merged():
 rows,issues=calculate_comparison([offer('A',15),offer('B',14),offer('C',12)],[volume('A',100),volume('B',200)],{'M1':['A','B']})
 best=best_alternatives(rows)
 assert len(best)==2 and {r['current_supplier']:r['annual_volume'] for r in best}=={'A':100,'B':200}

def test_ambiguous_current_volume_blocked():
 rows,issues=calculate_comparison([offer('A',15),offer('B',12)],[volume('A',100),volume('A',100)],{'M1':'A'})
 assert not rows and issues[0]['reason']=='VOLUME_ALLOCATION_AMBIGUOUS'

def test_price_conflict_blocked():
 rows,issues=calculate_comparison([offer('A',15),offer('A',16),offer('B',12)],[volume('A',100)],{'M1':'A'})
 assert not rows and any(i['reason']=='AMBIGUOUS_VALID_OFFERS' for i in issues)

def test_negative_saving_visible():
 rows,_=calculate_comparison([offer('A',10),offer('B',12)],[volume('A',100)],{'M1':'A'})
 assert rows[0]['annual_potential_saving_eur']==-200
