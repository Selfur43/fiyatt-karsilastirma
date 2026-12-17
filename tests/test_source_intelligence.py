from io import BytesIO
from openpyxl import Workbook
from source_intelligence import inspect_bytes,MONTHLY,PIVOT,SAMPLE,PRICE,CBD,EMAIL_TEXT,EMAIL_TABLE

def pack(w):
 b=BytesIO();w.save(b);return b.getvalue()

def test_monthly():
 w=Workbook();s=w.active;s.title='Sayfa1';s.append(['Malzeme No','Malzeme Kodu','Malzeme Sınıfı','Firma','Net Alım','Dönem','Yıl'])
 report=inspect_bytes(pack(w),'p.xlsx')
 assert MONTHLY in report.detected_types and report.status=='RECOGNIZED'

def test_pivot():
 w=Workbook();s=w.active;s.title='Tedarikçi bazında';s.append(['','','','',2025,2026]);s.append(['Malzeme No','Malzeme Kodu','Firma','Malzeme Sınıfı'])
 assert PIVOT in inspect_bytes(pack(w),'p.xlsx').detected_types

def test_price():
 w=Workbook();s=w.active;s.append(['Material Code','Material Name','Supplier','Unit Price €','Unit Price $'])
 assert PRICE in inspect_bytes(pack(w),'p.xlsx').detected_types

def test_sample():
 w=Workbook();s=w.active;s.title='2026';s.append(['DRAWING NR','DESCRIPTION','EAU','SUPPLIER','UNIT PRICE'])
 assert SAMPLE in inspect_bytes(pack(w),'p.xlsx').detected_types

def test_cbd():
 w=Workbook();s=w.active;s.title='Piece Price';s['D8']='Vibracoustic Part #';s['D11']='Part Name (i.e... Outer, Inner)';s['G8']='Requested Volume / Year'
 assert CBD in inspect_bytes(pack(w),'p.xlsx').detected_types

def test_email():
 assert EMAIL_TEXT in inspect_bytes(b'123456 icin 12,50 EUR','offer.txt').detected_types
 assert EMAIL_TABLE in inspect_bytes(b'<table><tr><td>123</td></tr></table>','offer.html').detected_types

def test_unknown():
 w=Workbook();assert inspect_bytes(pack(w),'x.xlsx').status=='UNKNOWN'
