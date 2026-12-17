"""Evidence-first quotation parser. Quoted history is never treated as a fresh offer."""
from __future__ import annotations
import re,io,hashlib
from datetime import datetime,timezone
from decimal import Decimal,InvalidOperation
from email import policy
from email.parser import BytesParser
from html.parser import HTMLParser
from dataclasses import dataclass,asdict
from openpyxl import load_workbook

def money(v):
 if v is None:return None
 s=str(v).strip().replace(' ','').replace('\u00a0','')
 if ',' in s and '.' in s:s=s.replace('.','').replace(',','.') if s.rfind(',')>s.rfind('.') else s.replace(',','')
 elif ',' in s:s=s.replace(',','.')
 try:
  d=Decimal(s);return d if d.is_finite() else None
 except InvalidOperation:return None

def dateparse(v):
 if isinstance(v,datetime):return v if v.tzinfo else v.replace(tzinfo=timezone.utc)
 if not v:return None
 try:
  d=datetime.fromisoformat(str(v).replace('Z','+00:00'))
  return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
 except ValueError:pass
 try:
  from email.utils import parsedate_to_datetime
  d=parsedate_to_datetime(str(v));return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
 except Exception:return None

@dataclass
class Quote:
 code:str
 supplier:str
 price:str
 currency:str
 sent_at:str
 source:str
 location:str
 context:str
 status:str='REVIEW_REQUIRED'
 def dict(self):return asdict(self)

class Tables(HTMLParser):
 def __init__(self):super().__init__();self.tables=[];self.table=None;self.row=None;self.cell=None
 def handle_starttag(self,tag,attrs):
  if tag=='table':self.table=[]
  elif tag=='tr' and self.table is not None:self.row=[]
  elif tag in ('td','th') and self.row is not None:self.cell=[]
 def handle_data(self,data):
  if self.cell is not None:self.cell.append(data)
 def handle_endtag(self,tag):
  if tag in ('td','th') and self.cell is not None and self.row is not None:self.row.append(''.join(self.cell).strip());self.cell=None
  elif tag=='tr' and self.row is not None and self.table is not None:self.table.append(self.row);self.row=None
  elif tag=='table' and self.table is not None:self.tables.append(self.table);self.table=None

BOUNDARY=re.compile(r'(?im)^\s*(?:On .{6,120} wrote:|From:\s|Gönderen:\s|Kimden:\s|-----Original Message-----|_{8,}|-{5,}\s*Forwarded message)')
TEXT=re.compile(r'(?i)\b(?P<code>[A-Z0-9][A-Z0-9._-]{3,})\s+(?:numaral[ıi]\s+ürün\s+için\s+fiyat[ıi]m[ıi]z\s+|(?:için|:|price\s*[:=])\s*)(?P<amount>\d[\d.,]*)\s*(?P<currency>EUR|EURO|USD|TRY|TL)\b')

def current_part(body):
 m=BOUNDARY.search(body)
 return body[:m.start()] if m else body

def extract_text(text,supplier,when,source):
 quotes=[];review=[]
 active=current_part(text)
 for lineno,line in enumerate(active.splitlines(),1):
  matches=list(TEXT.finditer(line))
  if len(matches)>1:review.append({'source':source,'reason':'MULTIPLE_TEXT_PRICES_SAME_LINE','location':f'line {lineno}'});continue
  if not matches:
   if re.search(r'(?i)\b(EUR|USD|TRY)\b',line):review.append({'source':source,'reason':'UNPARSED_PRICE_LINE','location':f'line {lineno}','preview':line[:120]})
   continue
  m=matches[0];p=money(m['amount']);cur={'EURO':'EUR','TL':'TRY'}.get(m['currency'].upper(),m['currency'].upper())
  if p is None or p<=0:review.append({'source':source,'reason':'INVALID_PRICE','location':f'line {lineno}'});continue
  quotes.append(Quote(m['code'].upper(),supplier,str(p),cur,when,source,f'line {lineno}',line[:180]).dict())
 return quotes,review

def extract_html(html,supplier,when,source):
 p=Tables();p.feed(current_part(html));quotes=[];issues=[]
 for ti,table in enumerate(p.tables,1):
  if not table:continue
  h=[''.join(ch for ch in x.lower() if ch.isalnum()) for x in table[0]]
  def col(*keys):return next((i for i,x in enumerate(h) if any(k in x for k in keys)),None)
  code=col('materialcode','drawingnr','partnumber','malzemekodu');price=col('unitprice','price','fiyat');currency=col('currency','parabirimi','doviz');sup=col('supplier','tedarikci','firma')
  if code is None or price is None:issues.append({'source':source,'reason':'TABLE_HEADERS_UNRECOGNIZED','location':f'table {ti}'});continue
  for ri,row in enumerate(table[1:],2):
   if max(code,price)>=len(row):continue
   code_value=row[code].strip();price_text=row[price].strip();price_match=re.search(r'(?i)([\d.,]+)\s*(EUR|EURO|USD|TRY|TL)',price_text)
   cur=row[currency].upper().strip() if currency is not None and currency<len(row) else None
   if price_match:amount=money(price_match[1]);cur=cur or price_match[2].upper()
   else:amount=money(price_text)
   cur={'EURO':'EUR','TL':'TRY'}.get(cur,cur)
   name=row[sup].strip() if sup is not None and sup<len(row) else supplier
   if not code_value or amount is None or amount<=0 or cur not in ('EUR','USD','TRY'):
    issues.append({'source':source,'reason':'TABLE_ROW_AMBIGUOUS','location':f'table {ti} row {ri}'});continue
   quotes.append(Quote(code_value.upper(),name,str(amount),cur,when,source,f'table {ti} row {ri}',' | '.join(row)[:180]).dict())
 return quotes,issues

def read_mail(blob,filename):
 """Read one .msg or .eml. Embedded previous correspondence is historical context only."""
 suffix=filename.lower().rsplit('.',1)[-1]
 if suffix=='msg':
  try:import extract_msg
  except ImportError as e:raise RuntimeError('extract-msg is required for .msg files') from e
  msg=extract_msg.openMsg(io.BytesIO(blob))
  try:
   sender=str(getattr(msg,'sender','') or '')
   when=dateparse(getattr(msg,'date',None))
   html=getattr(msg,'htmlBody',None)
   if isinstance(html,bytes):html=html.decode('utf-8',errors='replace')
   body=str(getattr(msg,'body','') or '')
  finally:msg.close()
 elif suffix=='eml':
  msg=BytesParser(policy=policy.default).parsebytes(blob)
  sender=str(msg.get('From',''));when=dateparse(msg.get('Date'))
  part=msg.get_body(preferencelist=('html','plain'))
  html=part.get_content() if part and part.get_content_type()=='text/html' else ''
  plain=msg.get_body(preferencelist=('plain',));body=plain.get_content() if plain else ''
 else:raise ValueError('Expected .msg or .eml')
 sent=when.isoformat() if when else ''
 quotes,issues=extract_text(body,sender,sent,filename)
 if html:
  hq,hi=extract_html(html,sender,sent,filename);quotes.extend(hq);issues.extend(hi)
 if not when:issues.append({'source':filename,'reason':'MISSING_SENT_DATE'})
 if not sender:issues.append({'source':filename,'reason':'MISSING_SENDER'})
 # A single email may quote the same offer in both HTML and plain text.
 unique={}
 for q in quotes:
  k=(q['code'],q['supplier'],q['price'],q['currency'])
  if k not in unique:unique[k]=q
 return list(unique.values()),issues

def choose_latest(quotes):
 """Latest explicit message per (material,supplier); ties/conflicts require review."""
 from collections import defaultdict
 groups=defaultdict(list)
 for q in quotes:groups[(q['code'].upper(),q['supplier'].casefold())].append(q)
 selected=[];issues=[]
 for key,rows in groups.items():
  dated=[(dateparse(q.get('sent_at')),q) for q in rows]
  dated=[(d,q) for d,q in dated if d]
  if not dated:issues.append({'code':key[0],'reason':'NO_RELIABLE_TIMESTAMP'});continue
  latest=max(d for d,q in dated)
  candidates=[q for d,q in dated if d==latest]
  distinct={(q['price'],q['currency']) for q in candidates}
  if len(distinct)>1:issues.append({'code':key[0],'reason':'CONFLICTING_LATEST_QUOTES','sent_at':latest.isoformat()});continue
  selected.append(candidates[0])
 return selected,issues
