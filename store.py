"""Transactional local SQLite prototype. For production, migrate to IT-approved PostgreSQL."""
import sqlite3,json,hashlib
from datetime import datetime,timezone
from pathlib import Path

def connect(path):
 con=sqlite3.connect(path,timeout=20)
 con.execute('PRAGMA foreign_keys=ON')
 con.executescript('''CREATE TABLE IF NOT EXISTS sources(id INTEGER PRIMARY KEY,filename TEXT NOT NULL,sha256 TEXT NOT NULL UNIQUE,kind TEXT NOT NULL,created_at TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS base_records(id INTEGER PRIMARY KEY,source_id INTEGER NOT NULL REFERENCES sources(id),code TEXT NOT NULL,supplier TEXT NOT NULL,year INTEGER,quantity TEXT,price TEXT,currency TEXT,unit TEXT,source_sheet TEXT,source_cell TEXT,kind TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS quote_candidates(id INTEGER PRIMARY KEY,source_id INTEGER NOT NULL REFERENCES sources(id),code TEXT NOT NULL,supplier TEXT,price TEXT NOT NULL,currency TEXT NOT NULL,sent_at TEXT,location TEXT,context TEXT,status TEXT NOT NULL DEFAULT 'REVIEW_REQUIRED');
 CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,at TEXT NOT NULL,action TEXT NOT NULL,details TEXT NOT NULL);
 CREATE INDEX IF NOT EXISTS ix_base_code ON base_records(code);CREATE INDEX IF NOT EXISTS ix_quote_code ON quote_candidates(code);''')
 return con

def add_source(con,name,blob,kind,base=None,quotes=None):
 digest=hashlib.sha256(blob).hexdigest()
 with con:
  existing=con.execute('SELECT id FROM sources WHERE sha256=?',(digest,)).fetchone()
  if existing:return existing[0],False
  cur=con.execute('INSERT INTO sources(filename,sha256,kind,created_at) VALUES(?,?,?,?)',(name,digest,kind,datetime.now(timezone.utc).isoformat()))
  sid=cur.lastrowid
  for r in base or []:
   con.execute('INSERT INTO base_records(source_id,code,supplier,year,quantity,price,currency,unit,source_sheet,source_cell,kind) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
    (sid,r.get('code'),r.get('supplier'),r.get('year'),str(r.get('quantity')) if r.get('quantity') is not None else None,str(r.get('price')) if r.get('price') is not None else None,r.get('currency'),r.get('unit'),r.get('sheet'),r.get('cell'),r.get('kind','UNKNOWN')))
  for q in quotes or []:
   con.execute('INSERT INTO quote_candidates(source_id,code,supplier,price,currency,sent_at,location,context,status) VALUES(?,?,?,?,?,?,?,?,?)',
    (sid,q['code'],q.get('supplier'),q['price'],q['currency'],q.get('sent_at'),q.get('location'),q.get('context'),q.get('status','REVIEW_REQUIRED')))
  con.execute('INSERT INTO audit(at,action,details) VALUES(?,?,?)',(datetime.now(timezone.utc).isoformat(),'SOURCE_IMPORTED',json.dumps({'source_id':sid,'hash':digest,'rows':len(base or []),'quotes':len(quotes or [])})))
 return sid,True

def lookup(con,code):
 rows=con.execute('SELECT s.filename,b.supplier,b.year,b.quantity,b.price,b.currency,b.unit,b.source_sheet,b.source_cell,b.kind FROM base_records b JOIN sources s ON s.id=b.source_id WHERE b.code=?',(code,)).fetchall()
 return [dict(zip(['source','supplier','year','quantity','price','currency','unit','sheet','cell','kind'],r)) for r in rows]

def pending(con):
 rows=con.execute('SELECT id,code,supplier,price,currency,sent_at,location,status FROM quote_candidates ORDER BY id DESC').fetchall()
 return [dict(zip(['id','code','supplier','price','currency','sent_at','location','status'],r)) for r in rows]

def approve(con,quote_id,approver):
 if not approver.strip():raise ValueError('Approver is required')
 with con:
  row=con.execute('SELECT status FROM quote_candidates WHERE id=?',(quote_id,)).fetchone()
  if not row or row[0]!='REVIEW_REQUIRED':raise ValueError('Quote is not pending')
  con.execute('UPDATE quote_candidates SET status=? WHERE id=?',('APPROVED',quote_id))
  con.execute('INSERT INTO audit(at,action,details) VALUES(?,?,?)',(datetime.now(timezone.utc).isoformat(),'QUOTE_APPROVED',json.dumps({'quote_id':quote_id,'approver':approver})))
