"""Quick Quote Comparison: staged sources, conservative .msg handling, approved offers."""
import io,os,tempfile
from datetime import date
from decimal import Decimal
import pandas as pd
import streamlit as st
from store import connect,add_source,lookup,pending,approve
from quote_engine import read_mail,choose_latest,money
from cbd_reader import extract_cbd
st.set_page_config(page_title='Purchasing Quick Quote',page_icon='📩',layout='wide')
st.title('📩 Purchasing | Quick Quote Comparison')
st.warning('Ticari verileri yalnızca şirketin onayladığı ortamda işleyin. Community Cloud diskindeki SQLite kalıcı değildir.')
DB=os.environ.get('PURCHASING_DB','/tmp/purchasing_demo.sqlite3')
con=connect(DB)
with st.sidebar:
 section=st.radio('Bölüm',['Mevcut fiyat veritabanı','Yeni .msg / CBD teklifi','Hızlı karşılaştırma','Teklif onayı ve denetim'])
if section=='Mevcut fiyat veritabanı':
 st.subheader('Kaynak veritabanı')
 st.caption('Üç temel kaynağın kayıtlarını önce onaylı içe aktarma işleminden geçir. Aynı dosya özeti tekrar kaydedilmez.')
 files=st.file_uploader('Kaynak Excel dosyaları',type=['xlsx','xlsm'],accept_multiple_files=True)
 if st.button('Kaynakları aktar'):
  from openpyxl import load_workbook
  for f in files or []:
   try:
    wb=load_workbook(io.BytesIO(f.getvalue()),read_only=True,data_only=True)
    rows=[]
    for ws in wb:
     for i,row in enumerate(ws.iter_rows(values_only=True),1):
      if i>75:break
      labels=[str(v or '').strip().lower() for v in row]
      if 'malzeme kodu' in labels and 'firma' in labels and 'net alım' in labels:
       idx={k:labels.index(k) for k in ['malzeme kodu','firma','net alım','yıl'] if k in labels}
       for rn,data in enumerate(ws.iter_rows(min_row=i+1,values_only=True),i+1):
        if len(data)<=max(idx.values()):continue
        code=data[idx['malzeme kodu']];sup=data[idx['firma']];qty=data[idx['net alım']]
        if code and sup and money(qty) is not None:
         rows.append(dict(code=str(code),supplier=str(sup),quantity=str(money(qty)),year=data[idx['yıl']] if 'yıl' in idx else None,kind='ACTUAL_MONTHLY',sheet=ws.title,cell=f'{rn}'))
       break
      if 'material code' in labels and 'supplier' in labels:
       ci=labels.index('material code');si=labels.index('supplier')
       pricecols=[(j,c) for j,c in enumerate(labels) if c in ['unit price €','unit price $','unit price tl']]
       for rn,data in enumerate(ws.iter_rows(min_row=i+1,values_only=True),i+1):
        if len(data)<=max(ci,si):continue
        for j,c in pricecols:
         if j<len(data) and money(data[j]) is not None and data[ci] and data[si]:
          rows.append(dict(code=str(data[ci]),supplier=str(data[si]),price=str(money(data[j])),currency={'unit price €':'EUR','unit price $':'USD','unit price tl':'TRY'}[c],unit='PCS',kind='PRICE_UNVERIFIED',sheet=ws.title,cell=f'{rn}'))
       break
    wb.close()
    if not rows:st.warning(f'{f.name}: desteklenen başlıklar bulunamadı, hiçbir kayıt kaydedilmedi.');continue
    _,new=add_source(con,f.name,f.getvalue(),'BASE',base=rows)
    st.success(f'{f.name}: {len(rows)} ham kayıt, '+('kaydedildi' if new else 'zaten mevcut'))
   except Exception as e:st.error(f'{f.name}: {e}')
 st.caption('Kaynak verileri ham ve doğrulanmamıştır. Bu ekran tam numune takip/CBD/pivot okuyucusu yerine geçmez.')
elif section=='Yeni .msg / CBD teklifi':
 st.subheader('Yeni tedarikçi teklifi')
 uploads=st.file_uploader('MSG, EML veya CBD Excel',type=['msg','eml','xlsx'],accept_multiple_files=True)
 if st.button('Teklif adaylarını çıkar',type='primary'):
  allquotes=[];allissues=[]
  for f in uploads or []:
   try:
    q,issues=extract_cbd(f.getvalue(),f.name) if f.name.lower().endswith('.xlsx') else read_mail(f.getvalue(),f.name)
    allquotes+=q;allissues+=issues
    if q:add_source(con,f.name,f.getvalue(),'NEW_QUOTE',quotes=q)
   except Exception as e:allissues.append({'source':f.name,'reason':'READ_FAILED','detail':str(e)})
  latest,issues=choose_latest(allquotes);allissues+=issues
  st.session_state['latest_quote_candidates']=latest
  st.dataframe(pd.DataFrame(latest),width='stretch',hide_index=True)
  st.dataframe(pd.DataFrame(allissues),width='stretch',hide_index=True)
 st.info('Alıntılanmış eski e-posta tabloları yeni teklif sayılmaz. En son gönderilmiş e-postanın tabloyu güncellediği kesin değilse insan onayı gerekir.')
elif section=='Hızlı karşılaştırma':
 code=st.text_input('Material Code')
 if code:
  rows=lookup(con,code)
  st.dataframe(pd.DataFrame(rows),width='stretch',hide_index=True)
  st.subheader('Yeni teklif adayları')
  candidates=[q for q in pending(con) if q['code'].upper()==code.upper()]
  st.dataframe(pd.DataFrame(candidates),width='stretch',hide_index=True)
  st.caption('Tasarruf hesabı yalnızca onaylı mevcut fiyat, tedarikçi, EUR/PCS kuru ve yıllık hacim ile yapılabilir.')
  current=st.number_input('Onaylı mevcut EUR/PCS',min_value=0.0,value=0.0)
  annual=st.number_input('Onaylı yıllık adet',min_value=0.0,value=0.0)
  new=st.number_input('Onaylı yeni EUR/PCS',min_value=0.0,value=0.0)
  if current>0 and annual>0 and new>0:
   delta=Decimal(str(current))-Decimal(str(new));qty=Decimal(str(annual))
   c1,c2,c3=st.columns(3)
   c1.metric('Birim fark',f'{delta:.2f} EUR')
   c2.metric('Fiyat avantajı',f'{delta/Decimal(str(current))*100:.2f}%')
   c3.metric('Potansiyel yıllık tasarruf',f'{delta*qty:,.2f} EUR')
else:
 st.subheader('Onay kuyruğu')
 candidates=pending(con)
 st.dataframe(pd.DataFrame(candidates),width='stretch',hide_index=True)
 if candidates:
  ident=st.selectbox('Teklif kaydı', [q['id'] for q in candidates if q['status']=='REVIEW_REQUIRED']) if any(q['status']=='REVIEW_REQUIRED' for q in candidates) else None
  approver=st.text_input('Onaylayan kişi')
  if ident and st.button('Teklifi onayla'):
   try:approve(con,ident,approver);st.success('Teklif geçmişine onaylı olarak kaydedildi.');st.rerun()
   except Exception as e:st.error(str(e))
 st.caption('Onay kaydı, teklifin ERP sözleşme fiyatı olarak otomatik aktifleştirildiği anlamına gelmez.')
