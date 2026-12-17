from io import BytesIO
from openpyxl import Workbook
from source_readers import extract

def pack(w):
 b=BytesIO();w.save(b);return b.getvalue()
def test_monthly():
 w=Workbook();s=w.active;s.title='Sayfa1';s.append(['Malzeme No','Malzeme Kodu','Malzeme Sınıfı','Firma','Net Alım','Dönem','Yıl']);s.append([1,'M1','C','A',100,'Ocak',2026]);s.append([1,'M1','C','B',200,'Şubat',2026]);rows,issues=extract(pack(w),'a.xlsx');assert len(rows)==2 and {r['supplier'] for r in rows}=={'A','B'}
def test_pivot_no_double():
 w=Workbook();s=w.active;s.title='Sayfa1';s.append(['Malzeme No','Malzeme Kodu','Malzeme Sınıfı','Firma','Net Alım','Dönem','Yıl']);s.append([1,'M1','C','A',100,'Ocak',2026]);p=w.create_sheet('Tedarikçi bazında');p.append(['','','','',2025,2026]);p.append(['Malzeme No','Malzeme Kodu','Firma','Malzeme Sınıfı']);p.append([1,'M1','A','C',10,100]);rows,issues=extract(pack(w),'a.xlsx');assert len(rows)==1 and any(x[2]=='PIVOT_SKIPPED' for x in issues)
def test_price():
 w=Workbook();s=w.active;s.append(['Material Code','Material Name','Supplier','Unit Price €','Unit Price $']);s.append(['M1','P','A',10,12]);rows,_=extract(pack(w),'p.xlsx');assert {r['currency'] for r in rows}=={'EUR','USD'}
def test_email():
 rows,_=extract('123456 numaralı ürün için fiyatımız 12,50 EUR'.encode(),'e.txt');assert len(rows)==1 and rows[0]['status']=='REVIEW_SUPPLIER_IDENTITY'
