from quote_engine import extract_text,extract_html,choose_latest
from store import connect,add_source,lookup,pending,approve

def test_quoted_history_excluded():
 text='MAT-1001 için 11,80 EUR\nFrom: old sender\nMAT-1001 için 15,00 EUR'
 quotes,_=extract_text(text,'Supplier A','2026-12-17T10:00:00+00:00','a.eml')
 assert len(quotes)==1 and quotes[0]['price']=='11.80'

def test_latest_email_wins():
 q=[dict(code='M1001',supplier='A',price='15',currency='EUR',sent_at='2026-12-16T10:00:00+00:00'),dict(code='M1001',supplier='A',price='12',currency='EUR',sent_at='2026-12-17T10:00:00+00:00')]
 selected,issues=choose_latest(q)
 assert selected[0]['price']=='12' and not issues

def test_same_timestamp_conflict_review():
 q=[dict(code='M1001',supplier='A',price=p,currency='EUR',sent_at='2026-12-17T10:00:00+00:00') for p in ['12','13']]
 assert not choose_latest(q)[0]

def test_html_multiple_products():
 html='<table><tr><th>Material Code</th><th>Supplier</th><th>Unit Price</th></tr><tr><td>M1001</td><td>A</td><td>12,50 EUR</td></tr><tr><td>M1002</td><td>A</td><td>13,20 EUR</td></tr></table>'
 q,issues=extract_html(html,'A','2026-12-17T10:00:00+00:00','mail.eml')
 assert len(q)==2 and {x['code'] for x in q}=={'M1001','M1002'}

def test_persistence_and_approval(tmp_path):
 con=connect(str(tmp_path/'db.sqlite3'))
 add_source(con,'prices.xlsx',b'first','BASE',base=[dict(code='M1001',supplier='A',price='15',currency='EUR',unit='PCS',kind='PRICE')])
 add_source(con,'mail.eml',b'second','NEW_QUOTE',quotes=[dict(code='M1001',supplier='B',price='12',currency='EUR',sent_at='2026-12-17T10:00:00+00:00',location='line 1')])
 assert len(lookup(con,'M1001'))==1
 ident=pending(con)[0]['id'];approve(con,ident,'Buyer')
 con.close()
 again=connect(str(tmp_path/'db.sqlite3'))
 assert pending(again)[0]['status']=='APPROVED'
