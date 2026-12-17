"""15 purchasing acceptance scenarios using synthetic, non-company inputs."""
from io import BytesIO
from datetime import date
from decimal import Decimal
from openpyxl import Workbook
from source_readers import extract
from source_intelligence import inspect_bytes
from smart_material import build_material_master,match_material
from purchasing_analytics import fx_rates,annual_volumes
from matching_validation import validate_matches
from price_comparison import calculate_comparison
from ux_intelligence import source_trace


def workbook(headers,records,sheet='Sheet1'):
 w=Workbook();ws=w.active;ws.title=sheet;ws.append(headers)
 for row in records:ws.append(row)
 b=BytesIO();w.save(b);return b.getvalue()

def test_01_same_material_different_suppliers():
 data=workbook(['Material Code','Material Name','Supplier','Unit Price €'],[['M1','Part','A',10],['M1','Part','B',9]])
 rows,_=extract(data,'p.xlsx');assert {(r['material_code'],r['supplier'],r['unit_price']) for r in rows}=={('M1','A',10),('M1','B',9)}

def test_02_same_supplier_different_materials():
 data=workbook(['Material Code','Material Name','Supplier','Unit Price €'],[['M1','Part 1','A',10],['M2','Part 2','A',11]])
 rows,_=extract(data,'p.xlsx');assert {r['material_code'] for r in rows}=={'M1','M2'}

def test_03_turkish_english_headers():
 data=workbook(['Malzeme No','Malzeme Kodu','Malzeme Sınıfı','Firma','Net Alım','Dönem','Yıl'],[[1,'M1','C','A',10,'Ocak',2026]],'Sayfa1')
 assert len(extract(data,'m.xlsx')[0])==1
 assert 'MONTHLY_PURCHASING' in inspect_bytes(data,'m.xlsx').detected_types

def test_04_typo_header_fails_closed():
 data=workbook(['Malzeme No','Malzeme Koduu','Malzeme Sınıfı','Firma','Net Alım','Dönem','Yıl'],[[1,'M1','C','A',10,'Ocak',2026]],'Sayfa1')
 rows,issues=extract(data,'m.xlsx');assert not rows and any(i[2]=='MONTHLY_HEADERS' for i in issues)

def test_05_duplicate_offers_are_flagged():
 from record_validation import validate_records
 base=dict(material_code_std='M1',material_name_std='Part',supplier_std='A',unit_price_std=10,currency_std='EUR',price_unit_std='PCS',effective_date_std='2026-01-01',source='p.xlsx',sheet='S',block='B',row=2,source_cells={'unit_price':'D2'})
 rows,_=validate_records([base,dict(base)],{'M1':'P1'},{'A':'S1'},date(2026,12,16))
 assert all('DUPLICATE_SOURCE_LOCATION' in r['quality_reasons'] for r in rows)

def test_06_multiple_currencies_separated():
 data=workbook(['Material Code','Material Name','Supplier','Unit Price €','Unit Price $'],[['M1','Part','A',10,12]])
 rows,_=extract(data,'p.xlsx');assert {r['currency'] for r in rows}=={'EUR','USD'}

def test_07_missing_fx_blocks_rate():
 rates,issues=fx_rates([],date(2026,12,16));assert 'USD' not in rates and rates['EUR']==1

def test_08_lookalike_material_code_not_approved():
 aliases,catalog,_=build_material_master([dict(canonical_id='P1',material_code='MAT-1001',material_name='Part',approved='YES')])
 assert match_material('MAT-100I','Part',None,aliases,catalog)['status']!='VERIFIED'

def test_09_current_year_annualization():
 records=[dict(material_code_std='M1',supplier_std='A',quantity_kind='NET_PURCHASE_MONTHLY',quantity_std=Decimal('100'),year_std=2026,month_std=i,standardization_issues=[],source='m.xlsx',sheet='Sayfa1',row=i,source_cells={'quantity':f'E{i}'}) for i in range(1,12)]
 classified,*_=validate_matches(records,{'M1':'P1'},{'A':'S1'})
 result,issues=annual_volumes(classified,date(2026,12,16),2026)
 assert result[0]['annual_volume']==Decimal('1200')

def test_10_historical_actual_not_projected():
 record=dict(material_code_std='M1',supplier_std='A',quantity_kind='NET_PURCHASE_ANNUAL_PIVOT',quantity_std=Decimal('100'),year_std=2025,standardization_issues=[],source='p.xlsx',sheet='S',row=2,source_cells={'quantity':'E2'})
 classified,*_=validate_matches([record],{'M1':'P1'},{'A':'S1'})
 result,_=annual_volumes(classified,date(2026,12,16),2025)
 assert result[0]['annual_volume']==100 and result[0]['volume_status']=='HISTORICAL_ACTUAL'

def test_11_cbd_ambiguous_layout_not_invented():
 w=Workbook();w.active.title='Piece Price';w.active['A1']='Total Cost';w.active['A2']='Total Cost';b=BytesIO();w.save(b)
 rows,issues=extract(b.getvalue(),'cbd.xlsx')
 assert not rows and any(x[2]=='CBD_AMBIGUOUS' for x in issues)

def test_12_outlook_text_offer_requires_supplier_review():
 rows,_=extract('123456 numaralı ürün için fiyatımız 12,50 EUR'.encode(),'quote.txt')
 assert len(rows)==1 and rows[0]['supplier'] is None and rows[0]['status']=='REVIEW_SUPPLIER_IDENTITY'

def test_13_source_cell_trace():
 rows,_=extract(workbook(['Material Code','Material Name','Supplier','Unit Price €'],[['M1','Part','A',10]]),'p.xlsx')
 assert rows[0]['source_cells']['unit_price']=='D2' and source_trace(rows[0])[0]['source']=='p.xlsx'

def test_14_savings_math():
 offers=[{'material':'P1','supplier':'A','price_eur':Decimal('15'),'effective':'2026-01-01'}, {'material':'P1','supplier':'B','price_eur':Decimal('12.5'),'effective':'2026-01-01'}]
 volumes=[{'material':'P1','supplier':'A','annual_volume':25000,'volume_status':'HISTORICAL_ACTUAL'}]
 result,_=calculate_comparison(offers,volumes,{'P1':'A'})
 assert result[0]['annual_potential_saving_eur']==62500

def test_15_reupload_replaces_only_same_source():
 from source_store import upsert_source
 state={}
 upsert_source(state,'a.xlsx',b'old',{},[1],[])
 upsert_source(state,'b.xlsx',b'other',{},[2],[])
 old_hash=state['a.xlsx']['hash']
 upsert_source(state,'a.xlsx',b'new',{},[3],[])
 assert state['a.xlsx']['hash']!=old_hash
 assert state['a.xlsx']['records']==[3]
 assert state['b.xlsx']['records']==[2] and len(state)==2
