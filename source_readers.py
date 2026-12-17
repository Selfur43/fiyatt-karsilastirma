"""Six-source purchasing extraction. Conservative: uncertain fields are reviewed.
Designed as a drop-in reader for the existing Streamlit stages 1-6.
"""
from __future__ import annotations
import io,re,unicodedata,datetime
from collections import defaultdict
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from openpyxl import load_workbook

HEADERS={
'code':['Malzeme Kodu','Material Code','DRAWING NR','Vibracoustic Part #'],
'number':['Malzeme No'],'class':['Malzeme Sınıfı'],'supplier':['Firma','Supplier','Supplier Name'],
'net':['Net Alım'],'period':['Dönem'],'year':['Yıl'],'name':['DESCRIPTION','Material Name','Part Name (i.e... Outer, Inner)'],
'eau':['EAU','Requested Volume / Year'],'unitprice':['UNIT PRICE'],'eur':['Unit Price €','Unit Price EUR'],
'usd':['Unit Price $','Unit Price USD'],'try':['Unit Price TL','Unit Price TRY'],'unit':['Birim'],
'sap':['SAP Code'],'effect':['Effect Date'],'updated':['Update Date'],'tool':['TOOL COST','TOTAL TOOL COST'],
'material':['MATERIAL','Material Grade'],'total':['Total Cost']}

def norm(v):
 s=str(v or '').replace('İ','I').replace('ı','i')
 s=unicodedata.normalize('NFKD',s).upper()
 return ''.join(c for c in s if c.isalnum() or c in '€$')
LOOKUP={norm(v):k for k,vals in HEADERS.items() for v in vals}
def field(v):return LOOKUP.get(norm(v))
def txt(v):
 if v is None:return ''
 if isinstance(v,(int,float)) and float(v).is_integer():return str(int(v))
 return str(v).strip()
def number(v):
 if v is None or isinstance(v,bool):return None
 if isinstance(v,(int,float)):return float(v)
 s=str(v).replace(' ','').replace('\u00a0','')
 if ',' in s and '.' in s:s=s.replace('.','').replace(',','.') if s.rfind(',')>s.rfind('.') else s.replace(',','')
 else:s=s.replace(',','.')
 try:return float(s)
 except ValueError:return None
def month(v):
 if isinstance(v,(datetime.date,datetime.datetime)):return v.month
 x=norm(v);names=['OCAK','SUBAT','MART','NISAN','MAYIS','HAZIRAN','TEMMUZ','AGUSTOS','EYLUL','EKIM','KASIM','ARALIK']
 if x in names:return names.index(x)+1
 n=number(v)
 return int(n) if n is not None and n.is_integer() and 1<=n<=12 else None

def record(source,sheet,block,row,**kwargs):
 base=dict(source=source,sheet=sheet,block=block,row=row,material_code=None,material_name=None,supplier=None,
 material_class=None,material_grade=None,sap_code=None,year=None,period=None,quantity=None,quantity_kind=None,
 unit_price=None,currency=None,price_unit=None,tool_cost=None,effective_date=None,source_cells={},status='RAW_UNVERIFIED')
 base.update(kwargs);return base

def scan_headers(ws,limit=100):
 for r in range(1,min(ws.max_row,limit)+1):
  cols=defaultdict(list)
  for c in range(1,min(ws.max_column,240)+1):
   k=field(ws.cell(r,c).value)
   if k:cols[k].append(c)
  yield r,cols

def extract_monthly(ws,filename,rows,issues):
 req={'number','code','class','supplier','net','period','year'}
 match=next(((r,c) for r,c in scan_headers(ws) if req<=set(c) and all(len(c[k])==1 for k in req)),None)
 if not match:
  issues.append((filename,ws.title,'MONTHLY_HEADERS','Seven unique headings not found'));return False
 hr,cols=match;col={k:v[0] for k,v in cols.items()}
 for r in range(hr+1,ws.max_row+1):
  get=lambda k:ws.cell(r,col[k])
  code=txt(get('code').value);sup=txt(get('supplier').value)
  if not code and not sup:continue
  q=number(get('net').value);y=number(get('year').value);m=month(get('period').value)
  if not code or not sup or q is None or y is None or int(y)!=y or m is None:
   issues.append((filename,f'{ws.title}!{r}','MONTHLY_INVALID','Code, supplier, net purchase, year or period invalid'));continue
  rows.append(record(filename,ws.title,'MONTHLY',r,material_code=code,supplier=sup,material_class=txt(get('class').value),
   year=int(y),period=m,quantity=q,quantity_kind='NET_PURCHASE_MONTHLY',
   source_cells={'material_code':get('code').coordinate,'supplier':get('supplier').coordinate,'quantity':get('net').coordinate,
                 'year':get('year').coordinate,'period':get('period').coordinate}))
 return True

def extract_pivot(ws,filename,rows,issues):
 req={'number','code','supplier','class'}
 match=next(((r,c) for r,c in scan_headers(ws) if req<=set(c) and all(len(c[k])==1 for k in req)),None)
 if not match:return False
 hr,cols=match;years={}
 for rr in ws.iter_rows(min_row=1,max_row=hr):
  for cell in rr:
   n=number(cell.value)
   if n is not None and n.is_integer() and 2015<=n<=2035:years[int(n)]=cell.column
 if not years:return False
 for r in range(hr+1,ws.max_row+1):
  code=txt(ws.cell(r,cols['code'][0]).value);sup=txt(ws.cell(r,cols['supplier'][0]).value)
  if not code or not sup:continue
  for y,c in years.items():
   q=number(ws.cell(r,c).value)
   if q is None:continue
   rows.append(record(filename,ws.title,'YEAR_PIVOT',r,material_code=code,supplier=sup,year=y,quantity=q,
     quantity_kind='NET_PURCHASE_ANNUAL_PIVOT',source_cells={'material_code':ws.cell(r,cols['code'][0]).coordinate,
     'supplier':ws.cell(r,cols['supplier'][0]).coordinate,'quantity':ws.cell(r,c).coordinate}))
 return True

def extract_tables(ws,filename,rows,issues):
 found=False
 for hr,unused in scan_headers(ws,60):
  anchors=[c for c in range(1,min(ws.max_column,240)+1) if field(ws.cell(hr,c).value)=='code']
  for i,left in enumerate(anchors):
   right=anchors[i+1]-1 if i+1<len(anchors) else min(ws.max_column,240)
   cols=defaultdict(list)
   for c in range(left,right+1):
    k=field(ws.cell(hr,c).value)
    if k:cols[k].append(c)
   if not {'code','supplier'}<=set(cols) or not ({'eur','usd','try','unitprice','eau'}&set(cols)):continue
   if len(cols['code'])!=1 or len(cols['supplier'])!=1:continue
   found=True
   end=min((r-1 for r,_ in scan_headers(ws) if r>hr and field(ws.cell(r,left).value)=='code'),default=ws.max_row)
   for r in range(hr+1,end+1):
    get=lambda k:ws.cell(r,cols[k][0]) if len(cols.get(k,[]))==1 else None
    code_cell=get('code');sup_cell=get('supplier');code=txt(code_cell.value);sup=txt(sup_cell.value)
    if not code and not sup:continue
    if field(code)=='code':break
    if not code or not sup:
     issues.append((filename,f'{ws.title}!{r}','IDENTITY','Missing material or supplier'));continue
    common={'material_code':code,'supplier':sup,'material_name':txt(get('name').value) if get('name') else None,
            'material_grade':txt(get('material').value) if get('material') else None,
            'sap_code':txt(get('sap').value) if get('sap') else None,
            'price_unit':txt(get('unit').value) if get('unit') else None,
            'effective_date':get('effect').value if get('effect') else None,
            'tool_cost':number(get('tool').value) if get('tool') else None}
    cells={'material_code':code_cell.coordinate,'supplier':sup_cell.coordinate}
    eau=get('eau')
    if eau is not None and number(eau.value) is not None and get('unitprice') is None:
     rows.append(record(filename,ws.title,f'BLOCK_{left}',r,**common,quantity=number(eau.value),quantity_kind='EAU_QUOTE',source_cells={**cells,'quantity':eau.coordinate}))
    for k,cur in [('eur','EUR'),('usd','USD'),('try','TRY'),('unitprice','UNKNOWN')]:
     pc=get(k)
     if pc is None or pc.value is None:continue
     amount=number(pc.value)
     if amount is None or amount<=0:
      issues.append((filename,pc.coordinate,'PRICE_INVALID',txt(pc.value)));continue
     rows.append(record(filename,ws.title,f'BLOCK_{left}',r,**common,unit_price=amount,currency=cur,quantity=number(eau.value) if k=='unitprice' and eau is not None else None,
                        quantity_kind='EAU_QUOTE' if k=='unitprice' and eau is not None else None,source_cells={**cells,'unit_price':pc.coordinate}))
 return found

def adjacent(ws,cell):
 # Ambiguous nearby values are rejected, not guessed.
 values=[]
 for c in range(cell.column+1,min(cell.column+5,ws.max_column)+1):
  other=ws.cell(cell.row,c)
  if other.value is not None and field(other.value) is None:values.append(other)
 return values[0] if len(values)==1 else None

def extract_cbd(wb,filename,rows,issues):
 if 'Piece Price' not in wb.sheetnames:return
 ws=wb['Piece Price'];labels=defaultdict(list)
 for row in ws.iter_rows(min_row=1,max_row=min(ws.max_row,110),max_col=min(ws.max_column,25)):
  for cell in row:
   k=field(cell.value)
   if k in {'code','name','supplier','eau','total'}:labels[k].append(cell)
 if not all(len(labels[k])==1 for k in ['code','name','supplier','eau','total']):
  issues.append((filename,ws.title,'CBD_AMBIGUOUS','Labels missing or repeated; requires manual review'));return
 cells={k:adjacent(ws,labels[k][0]) for k in ['code','name','supplier','eau','total']}
 if any(v is None for v in cells.values()):
  issues.append((filename,ws.title,'CBD_LAYOUT','Cannot safely determine form value cells'));return
 code=txt(cells['code'].value);sup=txt(cells['supplier'].value);price=number(cells['total'].value)
 if not code or not sup or price is None:
  issues.append((filename,ws.title,'CBD_VALUE','Missing code, supplier or numeric total cost'));return
 tooling=None
 if 'Tooling Quotation Form' in wb.sheetnames:
  tw=wb['Tooling Quotation Form'];hits=[]
  for row in tw.iter_rows(min_row=1,max_row=min(tw.max_row,75),max_col=min(tw.max_column,25)):
   for cell in row:
    if field(cell.value)=='tool':hits.append(cell)
  if len(hits)==1:
   tc=adjacent(tw,hits[0]);tooling=number(tc.value) if tc else None
  else:issues.append((filename,tw.title,'TOOL_REVIEW','Tooling cost label ambiguous'))
 rows.append(record(filename,ws.title,'CBD_FORM',cells['total'].row,material_code=code,material_name=txt(cells['name'].value),supplier=sup,
  unit_price=price,currency='UNKNOWN',tool_cost=tooling,source_cells={k:cell.coordinate for k,cell in cells.items()},status='CBD_CURRENCY_REVIEW'))
 q=number(cells['eau'].value)
 if q is not None:rows.append(record(filename,ws.title,'CBD_EAU',cells['eau'].row,material_code=code,supplier=sup,quantity=q,
  quantity_kind='EAU_QUOTE',source_cells={'quantity':cells['eau'].coordinate}))

class HTMLTables(HTMLParser):
 def __init__(self):super().__init__();self.tables=[];self.table=None;self.row=None;self.cell=None
 def handle_starttag(self,tag,attrs):
  if tag=='table':self.table=[]
  elif tag=='tr' and self.table is not None:self.row=[]
  elif tag in ('td','th') and self.row is not None:self.cell=[]
 def handle_data(self,data):
  if self.cell is not None:self.cell.append(data)
 def handle_endtag(self,tag):
  if tag in ('td','th') and self.cell is not None:self.row.append(''.join(self.cell).strip());self.cell=None
  elif tag=='tr' and self.row is not None:self.table.append(self.row);self.row=None
  elif tag=='table' and self.table is not None:self.tables.append(self.table);self.table=None

def extract_email(blob,filename,rows,issues):
 raw=blob.decode('utf-8-sig',errors='replace');sender=''
 if filename.lower().endswith('.eml'):
  msg=BytesParser(policy=policy.default).parsebytes(blob);sender=txt(msg.get('From'))
  part=msg.get_body(preferencelist=('html','plain'))
  if part:raw=part.get_content()
 if re.search(r'<table\b',raw,re.I):
  parser=HTMLTables();parser.feed(raw)
  for ti,table in enumerate(parser.tables,1):
   if not table:continue
   columns={field(h):i for i,h in enumerate(table[0]) if field(h)}
   if not {'code','supplier'}<=set(columns):
    issues.append((filename,f'Table {ti}','HTML_REVIEW','Missing code/supplier columns'));continue
   for ri,line in enumerate(table[1:],2):
    def get(k):return line[columns[k]] if k in columns and columns[k]<len(line) else None
    code=txt(get('code'));sup=txt(get('supplier'))
    if not code or not sup:continue
    for k,cur in [('eur','EUR'),('usd','USD'),('try','TRY'),('unitprice','UNKNOWN')]:
     v=number(get(k))
     if v is not None and v>0:rows.append(record(filename,f'HTML_{ti}',f'ROW_{ri}',ri,material_code=code,supplier=sup,
       material_name=txt(get('name')),unit_price=v,currency=cur,source_cells={'unit_price':f'table {ti} row {ri}'}))
 else:
  pattern=re.compile(r'\b([A-Z0-9][A-Z0-9._-]{3,})\s+numaral[ıi]\s+ürün\s+için\s+fiyat[ıi]m[ıi]z\s+([\d.,]+)\s*(EUR|USD|TRY|TL)\b',re.I)
  for n,line in enumerate(raw.splitlines(),1):
   found=list(pattern.finditer(line))
   if len(found)!=1:
    if re.search(r'\b(?:EUR|USD|TRY)\b',line,re.I):issues.append((filename,f'line {n}','EMAIL_REVIEW',line[:120]))
    continue
   m=found[0];price=number(m.group(2))
   if price is not None and price>0:
    rows.append(record(filename,'EMAIL','TEXT',n,material_code=m.group(1),supplier=None,unit_price=price,
      currency='TRY' if m.group(3).upper()=='TL' else m.group(3).upper(),source_cells={'unit_price':f'line {n}'},status='REVIEW_SUPPLIER_IDENTITY'))

def extract(blob,filename):
 rows=[];issues=[]
 if filename.lower().endswith(('.txt','.eml','.html','.htm')):extract_email(blob,filename,rows,issues)
 else:
  wb=load_workbook(io.BytesIO(blob),read_only=False,data_only=True)
  detail='Sayfa1' in wb.sheetnames and extract_monthly(wb['Sayfa1'],filename,rows,issues)
  for ws in wb:
   if detail and ws.title=='Sayfa1':continue
   if detail and norm(ws.title)=='TEDARIKCIBAZINDA':
    issues.append((filename,ws.title,'PIVOT_SKIPPED','Monthly detail is primary; no double count'));continue
   if ws.title in ['Piece Price','Tooling Quotation Form','Directions & Example']:continue
   if not extract_tables(ws,filename,rows,issues):extract_pivot(ws,filename,rows,issues)
  extract_cbd(wb,filename,rows,issues)
  wb.close()
 return rows,issues
