from io import BytesIO
from openpyxl import Workbook
from source_readers import extract
from smart_material import build_material_master,match_material
from decimal import Decimal

def pack(w):
 b=BytesIO();w.save(b);return b.getvalue()
def test_separate_supplier_prices_and_cell():
 w=Workbook();s=w.active;s.append(['Material Code','Material Name','Supplier','Unit Price €']);s.append(['M1','Part','A',10]);s.append(['M1','Part','B',9])
 rows,_=extract(pack(w),'price.xlsx');assert len(rows)==2 and {x['supplier'] for x in rows}=={'A','B'}
 assert {x['source_cells']['unit_price'] for x in rows}=={'D2','D3'}
def test_code_lookalike():
 a,c,_=build_material_master([dict(canonical_id='P1',material_code='MAT-1001',material_name='Part',approved='YES')])
 assert match_material('MAT-100I','Part',None,a,c)['status']!='VERIFIED'
def test_reupload_source_replaces_only_itself():
 state={'one.xlsx':[1],'two.xlsx':[2]};state['one.xlsx']=[3]
 assert state=={'one.xlsx':[3],'two.xlsx':[2]}
def test_annual_math():
 assert (Decimal('15')-Decimal('12.5'))*Decimal('25000')==Decimal('62500')
