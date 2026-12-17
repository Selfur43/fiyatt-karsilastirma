from io import BytesIO
from openpyxl import Workbook
from data_extraction import extract_bytes

def pack(w):
 b=BytesIO();w.save(b);return b.getvalue()

def test_monthly_cells_and_supplier_separation():
 w=Workbook();s=w.active;s.title='Sayfa1';s.append(['Malzeme No','Malzeme Kodu','Malzeme Sınıfı','Firma','Net Alım','Dönem','Yıl'])
 s.append([1,'M1','Class','A',100,'Ocak',2026]);s.append([1,'M1','Class','B',200,'Şubat',2026])
 rows,issues,report=extract_bytes(pack(w),'monthly.xlsx')
 assert len(rows)==2 and {r['supplier'] for r in rows}=={'A','B'}
 assert rows[0]['source_cells']['quantity']=='E2' and rows[0]['quantity_kind']=='NET_PURCHASE_MONTHLY'

def test_pivot():
 w=Workbook();s=w.active;s.title='Tedarikçi bazında';s.append(['','','','',2025,2026]);s.append(['Malzeme No','Malzeme Kodu','Firma','Malzeme Sınıfı']);s.append([1,'M1','A','Class',100,150])
 rows,issues,report=extract_bytes(pack(w),'pivot.xlsx')
 assert len(rows)==2 and {r['year'] for r in rows}=={2025,2026}

def test_sample():
 w=Workbook();s=w.active;s.title='2026';s.append(['DRAWING NR','DESCRIPTION','EAU','SUPPLIER','UNIT PRICE','TOOL COST']);s.append(['D1','Part',100,'A',12.5,500]);s.append(['D1','Part',100,'B',11.5,600])
 rows,issues,report=extract_bytes(pack(w),'sample.xlsx')
 assert len(rows)==2 and {r['supplier'] for r in rows}=={'A','B'}
 assert rows[0]['currency']=='UNKNOWN' and rows[0]['source_cells']['unit_price']=='E2'

def test_price_currency():
 w=Workbook();s=w.active;s.append(['Material Code','Material Name','Supplier','Unit Price €','Unit Price $','Birim']);s.append(['M1','Part','A',10,12,'PCS'])
 rows,issues,report=extract_bytes(pack(w),'prices.xlsx')
 assert len(rows)==2 and {r['currency'] for r in rows}=={'EUR','USD'}
 assert {r['source_cells']['unit_price'] for r in rows}=={'D2','E2'}

def test_pivot_not_double_counted():
 w=Workbook();s=w.active;s.title='Sayfa1';s.append(['Malzeme No','Malzeme Kodu','Malzeme Sınıfı','Firma','Net Alım','Dönem','Yıl']);s.append([1,'M1','C','A',10,'Ocak',2026])
 p=w.create_sheet('Tedarikçi bazında');p.append(['','','','',2025,2026]);p.append(['Malzeme No','Malzeme Kodu','Firma','Malzeme Sınıfı']);p.append([1,'M1','A','C',50,100])
 rows,issues,report=extract_bytes(pack(w),'combined.xlsx')
 assert len(rows)==1 and rows[0]['quantity']==10
 assert any(i['reason']=='PIVOT_SKIPPED' for i in issues)

def test_email_text():
 rows,issues,report=extract_bytes('123456 numaralı ürün için fiyatımız 12,50 EUR'.encode(),'offer.txt')
 assert len(rows)==1 and rows[0]['unit_price']==12.5 and rows[0]['status']=='REVIEW_SUPPLIER_IDENTITY'
