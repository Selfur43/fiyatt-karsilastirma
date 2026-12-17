from io import BytesIO
from openpyxl import Workbook
from data_extraction import extract_bytes
from types import SimpleNamespace

def test_compatible_return_shape():
 w=Workbook();s=w.active;s.title='Sayfa1';s.append(['Malzeme No','Malzeme Kodu','Malzeme Sınıfı','Firma','Net Alım','Dönem','Yıl']);s.append([1,'M1','C','A',100,'Ocak',2026]);b=BytesIO();w.save(b)
 rows,issues,report=extract_bytes(b.getvalue(),'monthly.xlsx',SimpleNamespace(status='RECOGNIZED'))
 assert len(rows)==1 and isinstance(issues,list) and report.status=='RECOGNIZED'
 assert rows[0]['source_cells']['quantity']=='E2'
