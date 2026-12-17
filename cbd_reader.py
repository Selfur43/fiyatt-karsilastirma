"""CBD label-based extraction, with strict formula cache and currency checks."""
from io import BytesIO
from openpyxl import load_workbook
from quote_engine import money

def extract_cbd(blob,filename):
 wb=load_workbook(BytesIO(blob),read_only=True,data_only=True)
 issues=[];fields={};traces={}
 try:
  if 'Piece Price' not in wb.sheetnames:return [],[{'reason':'MISSING_PIECE_PRICE_SHEET'}]
  ws=wb['Piece Price']
  wanted={'VIBRACOUSTICPART':'code','PARTNAMEIEOUTERINNER':'name','SUPPLIERNAME':'supplier','REQUESTEDVOLUMEYEAR':'eau','TOTALCOST':'price'}
  from quote_engine import money
  import unicodedata
  def norm(x):return ''.join(c for c in unicodedata.normalize('NFKD',str(x or '').upper()) if c.isalnum())
  for row in ws.iter_rows(min_row=1,max_row=min(ws.max_row,110),max_col=min(ws.max_column,25)):
   for c in row:
    key=wanted.get(norm(c.value))
    if key:
     vals=[other for other in row[c.column:min(c.column+5,len(row))] if other.value is not None]
     if len(vals)==1 and key not in fields:fields[key]=vals[0].value;traces[key]=vals[0].coordinate
  if not all(fields.get(k) for k in ['code','supplier','price']):
   issues.append({'reason':'CBD_REQUIRED_FIELD_MISSING_OR_FORMULA_NOT_CACHED','fields_found':sorted(fields)})
   return [],issues
  p=money(fields['price'])
  if p is None or p<=0:return [],[{'reason':'CBD_PRICE_NOT_NUMERIC'}]
  issues.append({'reason':'CBD_CURRENCY_AND_PRICE_UNIT_REQUIRE_APPROVAL'})
  return [dict(code=str(fields['code']).strip(),supplier=str(fields['supplier']).strip(),price=str(p),currency='UNKNOWN',sent_at='',source=filename,location=traces.get('price',''),context='CBD Piece Price',status='REVIEW_REQUIRED')],issues
 finally:wb.close()
