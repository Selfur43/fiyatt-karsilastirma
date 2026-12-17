from database import connect,save_source,master,resolve
from readers import email_quotes,excel
from openpyxl import Workbook
from io import BytesIO

def test_persistent_master_and_dedup(tmp_path):
 p=str(tmp_path/'db.sqlite3');db=connect(p)
 master(db,'material','DRW-1','PART-1')
 sid,new=save_source(db,'x.xlsx',b'abc',records=[{'code':'DRW-1','supplier':'A','price':'10','currency':'EUR'}]);assert new
 assert save_source(db,'x.xlsx',b'abc')[1] is False
 db.close();db=connect(p);assert resolve(db,'material','DRW-1')=='PART-1'

def test_monthly_import():
 w=Workbook();s=w.active;s.append(['Malzeme Kodu','Firma','Net Alım','Dönem','Yıl']);s.append(['M1','A',100,'Ocak',2026]);b=BytesIO();w.save(b)
 rows,issues=excel(b.getvalue());assert len(rows)==1 and rows[0]['qty']=='100'
