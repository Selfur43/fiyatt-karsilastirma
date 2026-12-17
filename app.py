"""Stage 1 + 2: source detection and auditable raw extraction."""
import json
import io
import plotly.express as px
import streamlit as st
import pandas as pd
from source_intelligence import inspect_bytes
from data_extraction import extract_bytes,FIELDS
from data_standardization import standardize_records
from matching_validation import load_approved_maps,validate_matches,suggest_candidates
from smart_material import build_material_master,suggest_material_mappings,MASTER_FIELDS
from supplier_quality import build_supplier_master,FIELDS as SUPPLIER_FIELDS
from record_validation import validate_records,summary as validation_summary
from purchasing_analytics import compare as calculate_purchasing
from price_comparison import calculate_comparison,best_alternatives
from bi_pages import render_dashboard
from ux_intelligence import search_materials,filter_records,source_trace,excel_report
from source_store import upsert_source
from business_intelligence import filtered_results,kpis,supplier_summary,material_summary,volume_summary,quality_summary,chart_frame

st.set_page_config(page_title='Purchasing Intelligence | Data Extraction',page_icon='📦',layout='wide')
st.title('📦 Purchasing Intelligence')
st.caption('Aşama 1: Source Intelligence  |  Aşama 2: Data Extraction  |  Aşama 3: Data Standardization  |  Aşama 4: Matching & Validation  |  Aşama 5: Purchasing Analytics  |  Aşama 6: Business Intelligence')
st.warning('Standartlaştırma, kimlik doğrulama veya fiyat karşılaştırması değildir. Ham değerler korunur; belirsizlikler incelemeye ayrılır.')
if 'sources_stage2' not in st.session_state:st.session_state.sources_stage2={}

with st.sidebar:
 st.header('Veri aktarımı')
 st.info('Tekli/çoklu yükleme yapılabilir. Aynı isimli dosya yenilenirse yalnızca kendi kayıtları değiştirilir.')
 st.caption('Şirketin gizli Excel ve e-postalarını yalnızca BT tarafından onaylanmış ortamda yükleyin.')

files=st.file_uploader('Excel veya e-posta dosyalarını seçin',type=['xlsx','xlsm','txt','eml','html','htm'],accept_multiple_files=True)
if st.button('Kaynakları tanı ve verileri çıkar',type='primary'):
 for f in files or []:
  try:
   blob=f.getvalue();report=inspect_bytes(blob,f.name)
   records,issues,report=extract_bytes(blob,f.name,report)
   upsert_source(st.session_state.sources_stage2,f.name,blob,report.to_dict(),records,issues)
   st.success(f'{f.name}: {len(records)} ham kayıt, {len(issues)} kontrol notu, durum: {report.status}')
  except Exception as exc:
   st.error(f'{f.name}: {type(exc).__name__}: {exc}')

sources=st.session_state.sources_stage2
records=[r for s in sources.values() for r in s['records']]
issues=[i for s in sources.values() for i in s['issues']]
reports=[s['report'] for s in sources.values()]
standardized,standard_issues=standardize_records(records)
a,b,c,d=st.columns(4)
a.metric('Yüklenen kaynak',len(sources));b.metric('Ham kayıt',len(records));c.metric('Kontrol notu',len(issues));d.metric('Tanınan kaynak',sum(bool(r['detected_types']) for r in reports))

t1,t2,t3,t4,t5,t6,t7=st.tabs(['📚 Kaynak envanteri','📋 Çıkarılan veriler','🔤 Standartlaştırılmış veriler','🔗 Eşleştirme ve doğrulama','💶 Satın alma analizi','📊 Business Intelligence','🛡️ Denetim ve indirme'])
with t1:
 if reports:
  st.dataframe(pd.DataFrame([{'Dosya':r['filename'],'Durum':r['status'],'Türler':', '.join(r['detected_types']),'Tanınan blok':len(r['findings']),'Uyarı':len(r['warnings'])} for r in reports]),hide_index=True,use_container_width=True)
  selected=st.selectbox('Kaynak ayrıntıları',list(sources))
  rep=sources[selected]['report']
  for f in rep['findings']:
   with st.expander(f"{f['sheet']} | {f['source_type']} | {f['confidence']}"):
    st.write('Başlık satırı:',f['header_row'] or 'Form düzeni')
    st.dataframe(pd.DataFrame([{'Alan':k,'Hücreler':str(v)} for k,v in f['fields'].items()]),hide_index=True,use_container_width=True)
    for warning in f['warnings']:st.warning(warning)
  if st.button('Seçili kaynağı kaldır'):
   del st.session_state.sources_stage2[selected];st.rerun()
 else:st.info('Henüz kaynak yüklenmedi.')
with st.sidebar:
 st.markdown('### Akıllı malzeme arama')
 query_ux=st.text_input('Material Code / Material Name',key='ux20_search')
 if query_ux:
  suggestions=search_materials(standardized,query_ux)
  st.dataframe(pd.DataFrame(suggestions),hide_index=True,use_container_width=True)
  st.caption('Benzerlik yalnızca arama önerisidir; otomatik kimlik onayı değildir.')
with t2:
 if records:
  df=pd.DataFrame(records)
  source_filter=st.multiselect('Dosya filtresi',list(sources),default=list(sources))
  df=df[df.source.isin(source_filter)]
  search=st.text_input('Material Code, Material Name veya Supplier ara')
  if search:
   df=df[df[['material_code','material_name','supplier']].fillna('').astype(str).apply(lambda x:x.str.contains(search,case=False,regex=False)).any(axis=1)]
  st.dataframe(df.drop(columns=['source_cells']),hide_index=True,use_container_width=True)
  st.markdown('#### Kaynak hücre izleme')
  st.dataframe(df[['source','sheet','block','row','material_code','supplier','source_cells']],hide_index=True,use_container_width=True)
 else:st.info('Veri çıkarma sonuçları burada görüntülenecek.')
with t3:
 if standardized:
  df_std=pd.DataFrame(standardized)
  st.markdown('#### Standart alanlar')
  cols=['source','sheet','material_code_std','material_name_std','supplier_std','currency_std','price_unit_std','unit_price_std','quantity_std','year_std','month_std','effective_date_std','standardization_status']
  st.dataframe(df_std[cols].astype(str),hide_index=True,use_container_width=True)
  st.markdown('#### Ham değer ve standart değer karşılaştırması')
  audit_cols=['source','sheet','row','raw_material_code','material_code_std','raw_supplier','supplier_std','raw_currency','currency_std','raw_price_unit','price_unit_std','standardization_issues']
  st.dataframe(df_std[audit_cols].astype(str),hide_index=True,use_container_width=True)
 else:st.info('Henüz standartlaştırılacak ham kayıt bulunmuyor.')
with t4:
 st.subheader('Material Master ve Supplier Master')
 st.caption('Sadece approved=YES olan kayıtlar eşleştirmede kullanılır. Farklı kodlar veya benzer isimler kendiliğinden birleştirilmez.')
 mat_file=st.file_uploader('Onaylı malzeme eşleştirmeleri CSV: source_value,canonical_id,approved',type=['csv'],key='material_map')
 sup_file=st.file_uploader('Onaylı tedarikçi eşleştirmeleri CSV: source_value,canonical_id,approved',type=['csv'],key='supplier_map')
 def read_mapping(file,kind):
  if file is None:return {},[]
  try:
   frame=pd.read_csv(file,dtype=str,keep_default_na=False)
   required={'source_value','canonical_id','approved'}
   if not required<=set(frame.columns):return {},[{'reason':'MISSING_MAPPING_COLUMNS','type':kind,'detail':str(required-set(frame.columns))}]
   return load_approved_maps(frame.to_dict('records'),kind)
  except Exception as exc:return {},[{'reason':'MAPPING_READ_ERROR','type':kind,'detail':str(exc)}]
 material_map,mat_map_issues=read_mapping(mat_file,'material')
 supplier_map,sup_map_issues=read_mapping(sup_file,'supplier')
 st.markdown('#### Supplier Master | Onaylı tedarikçi kimlikleri')
 advanced_supplier_file=st.file_uploader('Gelişmiş Supplier Master CSV',type=['csv'],key='advanced_supplier_master')
 advanced_supplier_issues=[]
 if advanced_supplier_file is not None:
  try:
   supplier_df=pd.read_csv(advanced_supplier_file,dtype=str,keep_default_na=False)
   if set(SUPPLIER_FIELDS)<=set(supplier_df.columns):
    advanced_supplier_map,advanced_supplier_issues=build_supplier_master(supplier_df.to_dict('records'))
    for alias,sid in advanced_supplier_map.items():
     if alias in supplier_map and supplier_map[alias]!=sid:
      advanced_supplier_issues.append({'reason':'CONFLICT_WITH_EXISTING_SUPPLIER_MASTER','alias':alias})
      supplier_map.pop(alias,None)
     else:supplier_map[alias]=sid
   else:advanced_supplier_issues=[{'reason':'MISSING_SUPPLIER_COLUMNS','detail':str(set(SUPPLIER_FIELDS)-set(supplier_df.columns))}]
  except Exception as exc:advanced_supplier_issues=[{'reason':'SUPPLIER_MASTER_READ_ERROR','detail':str(exc)}]
 st.download_button('Supplier Master gelişmiş CSV şablonu',pd.DataFrame(columns=SUPPLIER_FIELDS).to_csv(index=False).encode('utf-8-sig'),file_name='supplier_master_advanced.csv',mime='text/csv')
 if advanced_supplier_issues:st.dataframe(pd.DataFrame(advanced_supplier_issues),hide_index=True,use_container_width=True)

 st.markdown('#### Gelişmiş Material Master (Material Code / SAP / Drawing)')
 master_file=st.file_uploader('Onaylı Material Master CSV',type=['csv'],key='rich_material_master')
 master_rows=[];rich_issues=[];rich_suggestions=[]
 if master_file is not None:
  try:
   rich_df=pd.read_csv(master_file,dtype=str,keep_default_na=False)
   if set(MASTER_FIELDS)<=set(rich_df.columns):
    master_rows=rich_df.to_dict('records')
    approved_aliases,rich_catalog,rich_issues=build_material_master(master_rows)
    # Explicitly approved aliases override no existing conflicting mapping.
    for code,canonical in approved_aliases.items():
     if code in material_map and material_map[code]!=canonical:
      rich_issues.append({'reason':'CONFLICT_WITH_EXISTING_MASTER','code':code})
      material_map.pop(code,None)
     else:material_map[code]=canonical
    rich_suggestions,extra_issues=suggest_material_mappings(standardized,master_rows)
    rich_issues.extend(extra_issues)
   else:rich_issues=[{'reason':'MISSING_MASTER_COLUMNS','detail':str(set(MASTER_FIELDS)-set(rich_df.columns))}]
  except Exception as exc:rich_issues=[{'reason':'MASTER_READ_ERROR','detail':str(exc)}]
 st.download_button('Material Master gelişmiş CSV şablonu',pd.DataFrame(columns=MASTER_FIELDS).to_csv(index=False).encode('utf-8-sig'),file_name='material_master_advanced.csv',mime='text/csv')
 if rich_suggestions:
  st.markdown('#### İsim benzerliği önerileri (yalnızca manuel inceleme)')
  st.dataframe(pd.DataFrame(rich_suggestions).astype(str),hide_index=True,use_container_width=True)
 if rich_issues:st.dataframe(pd.DataFrame(rich_issues).astype(str),hide_index=True,use_container_width=True)

 classified,pairs,match_reviews,summary=validate_matches(standardized,material_map,supplier_map)
 quality_records,quality_issues=validate_records(standardized,material_map,supplier_map)
 st.markdown('#### Veri kalite kontrol merkezi')
 q1,q2,q3=st.columns(3)
 q1.metric('VERIFIED',sum(r['quality_status']=='VERIFIED' for r in quality_records))
 q2.metric('REVIEW REQUIRED',sum(r['quality_status']=='REVIEW REQUIRED' for r in quality_records))
 q3.metric('REJECTED',sum(r['quality_status']=='REJECTED' for r in quality_records))
 if quality_records:
  st.dataframe(pd.DataFrame(quality_records)[['source','sheet','material_code_std','supplier_std','quality_status','quality_reasons','source_cells']].astype(str),hide_index=True,use_container_width=True)
 if quality_issues:
  with st.expander('Ayrıntılı doğrulama hataları'):
   st.dataframe(pd.DataFrame(quality_issues).astype(str),hide_index=True,use_container_width=True)

 material_suggestions,supplier_suggestions=suggest_candidates(standardized,material_map,supplier_map)
 a,b,c=st.columns(3)
 a.metric('Kimliği doğrulanan kayıt',sum(x['identity_status']=='VERIFIED' for x in classified))
 b.metric('Fiyat-hacim eşleşme adayı',len(pairs))
 c.metric('İnceleme kaydı',len(match_reviews)+len(mat_map_issues)+len(sup_map_issues))
 st.markdown('#### Malzeme ve tedarikçi eşleştirme adayları')
 st.caption('Bu adaylar otomatik onaylanmaz. Onaylı kod eşleştirmelerini CSV ile geri yükleyin.')
 left,right=st.columns(2)
 with left:
  st.dataframe(pd.DataFrame(material_suggestions),hide_index=True,use_container_width=True)
  st.download_button('Material Master şablonu CSV',pd.DataFrame(material_suggestions,columns=['source_value','description','canonical_id','approved']).to_csv(index=False).encode('utf-8-sig'),file_name='material_master_template.csv',mime='text/csv')
 with right:
  st.dataframe(pd.DataFrame(supplier_suggestions),hide_index=True,use_container_width=True)
  st.download_button('Supplier Master şablonu CSV',pd.DataFrame(supplier_suggestions,columns=['source_value','canonical_id','approved']).to_csv(index=False).encode('utf-8-sig'),file_name='supplier_master_template.csv',mime='text/csv')
 st.markdown('#### Onaylı kimlik çiftleri')
 st.dataframe(pd.DataFrame(summary),hide_index=True,use_container_width=True)
 st.markdown('#### Kaynak hücreleriyle eşleşme adayları')
 st.dataframe(pd.DataFrame(pairs),hide_index=True,use_container_width=True)
 st.markdown('#### Kontrol kuralı dağılımı')
 st.dataframe(pd.DataFrame(validation_summary(quality_records,quality_issues)['top_issues'],columns=['Kural','Adet']),hide_index=True,use_container_width=True)
 st.markdown('#### Eşleştirme sorunları')
 st.dataframe(pd.DataFrame(mat_map_issues+sup_map_issues+match_reviews),hide_index=True,use_container_width=True)
with t5:
 st.subheader('Purchasing Analytics | Doğrulanmış fiyat ve hacim karşılaştırması')
 st.caption('Fiyat ve hacimler ancak onaylı malzeme/tedarikçi eşleştirmeleri, tarihli kur, geçerli teklif ve PCS birimiyle hesaplanır.')
 from datetime import date
 comparison_date=st.date_input('Karşılaştırma tarihi',value=date.today(),key='analytics_date')
 selected_year=st.selectbox('Hacim yılı',list(range(comparison_date.year,2014,-1)),key='analytics_year')
 project=st.checkbox('Cari yıl için tamamlanan ay sayısına göre yıllık tahmin',value=True)
 allow_gaps=st.checkbox('Eksik ay içeren tahminleri açıkça onaylayarak kullan',value=False)
 st.markdown('#### Onaylı döviz kurları')
 st.write('CSV sütunları: currency,rate_to_eur,rate_date,approved. rate_to_eur = 1 birim para biriminin EUR karşılığı.')
 fx_file=st.file_uploader('Onaylı tarihli kur CSV dosyası',type=['csv'],key='fx_rates')
 fx_rows=[];fx_load_error=None
 if fx_file is not None:
  try:
   fx_df=pd.read_csv(fx_file,dtype=str,keep_default_na=False)
   if {'currency','rate_to_eur','rate_date','approved'}<=set(fx_df.columns):fx_rows=fx_df.to_dict('records')
   else:fx_load_error='Eksik kur sütunları: currency,rate_to_eur,rate_date,approved'
  except Exception as exc:fx_load_error=str(exc)
 if fx_load_error:st.error(fx_load_error)
 fx_template=pd.DataFrame(columns=['currency','rate_to_eur','rate_date','approved'])
 st.download_button('Kur CSV şablonu indir',fx_template.to_csv(index=False).encode('utf-8-sig'),file_name='approved_fx_template.csv',mime='text/csv')
 st.markdown('#### Mevcut tedarikçi seçimi')
 incumbent={}
 material_ids=sorted(set(x['canonical_material_id'] for x in classified if x.get('identity_status')=='VERIFIED' and x.get('canonical_material_id')))
 selected_materials=st.multiselect('Karşılaştırılacak onaylı malzemeler',material_ids,default=material_ids[:min(15,len(material_ids))])
 for material in selected_materials:
  suppliers=sorted(set(x['canonical_supplier_id'] for x in classified if x.get('identity_status')=='VERIFIED' and x.get('canonical_material_id')==material and x.get('canonical_supplier_id')))
  choice=st.selectbox(f'{material}: mevcut tedarikçi', ['Seçiniz']+suppliers,key='incumbent_'+material)
  if choice!='Seçiniz':incumbent[material]=choice
 eligible_records=[r for r in quality_records if r['quality_status']=='VERIFIED']
 analysis_results,analysis_volumes,analysis_offers,analysis_issues=calculate_purchasing(
  eligible_records,material_map,supplier_map,incumbent,fx_rows,comparison_date,selected_year,
  projection=project,allow_incomplete_months=allow_gaps)
 st.caption('Stage 5 yalnızca VERIFIED kayıtlarla hesaplanır; REVIEW REQUIRED ve REJECTED kayıtları tasarrufa girmez.')
 k1,k2,k3=st.columns(3)
 k1.metric('Karşılaştırılan malzeme',len(analysis_results))
 k2.metric('Potansiyel yıllık tasarruf (€)',f"{sum((float(x['annual_potential_saving_eur']) for x in analysis_results if x['annual_potential_saving_eur']>0),0):,.2f}")
 k3.metric('İnceleme kaydı',len(analysis_issues))
 if analysis_results:
  st.markdown('#### En düşük alternatif fiyat ve yıllık tasarruf')
  st.dataframe(pd.DataFrame(analysis_results).astype(str),hide_index=True,use_container_width=True)
 else:st.info('Henüz bütün ticari kontrolleri karşılayan bir fiyat-hacim karşılaştırması yok. Aşağıdaki kontrol listesini inceleyin.')
 with st.expander('Doğrulanmış fiyat teklifleri',expanded=False):st.dataframe(pd.DataFrame(analysis_offers).astype(str),hide_index=True,use_container_width=True)
 with st.expander('Yıllık hacim mutabakatı',expanded=False):st.dataframe(pd.DataFrame(analysis_volumes).astype(str),hide_index=True,use_container_width=True)
 st.markdown('#### A / B / C: Birim fiyat, yıllık maliyet ve tasarruf karşılaştırması')
 detailed_results,detailed_issues=calculate_comparison(analysis_offers,analysis_volumes,incumbent)
 if detailed_results:
  st.dataframe(pd.DataFrame(detailed_results).astype(str),hide_index=True,use_container_width=True)
  st.caption('Tüm uygun alternatifler ayrı gösterilir. Mevcut tedarikçi başına en düşük fiyat seçimi aşağıdadır.')
  st.dataframe(pd.DataFrame(best_alternatives(detailed_results)).astype(str),hide_index=True,use_container_width=True)
 else:
  st.info('A/B/C karşılaştırması için doğrulanmış EUR/PCS fiyat, yıllık hacim ve mevcut tedarikçi gerekli.')
 if detailed_issues:
  with st.expander('A/B/C karşılaştırma engelleri'):
   st.dataframe(pd.DataFrame(detailed_issues).astype(str),hide_index=True,use_container_width=True)
 st.markdown('#### Hesaplamayı engelleyen kontroller')
 st.dataframe(pd.DataFrame(analysis_issues).astype(str),hide_index=True,use_container_width=True)
with t6:
 render_dashboard(analysis_results,analysis_volumes,analysis_offers,analysis_issues,reports,records,standardized,classified,quality_records)
with t7:
 st.subheader('Gelişmiş filtreler ve kaynak izleme')
 filter_fields=[('Project','project'),('Supplier','supplier_std'),('Material Class','material_class_std'),('Year','year_std'),('Currency','currency_std'),('Price Status','quality_status')]
 choices={}
 cols=st.columns(3)
 for i,(label,field) in enumerate(filter_fields):
  values=sorted({str(r.get(field)) for r in quality_records if r.get(field) is not None})
  with cols[i%3]:choices[field]=st.multiselect(label,values,key='ux20_'+field)
 filtered=filter_records(quality_records,project=choices['project'],supplier=choices['supplier_std'],material_class=choices['material_class_std'],year=choices['year_std'],currency=choices['currency_std'],status=choices['quality_status'])
 st.dataframe(pd.DataFrame(filtered).astype(str),hide_index=True,use_container_width=True)
 if filtered:
  selected_row=st.selectbox('Kaynak hücre detayı',range(len(filtered)),format_func=lambda i:f"{filtered[i].get('material_code_std')} | {filtered[i].get('supplier_std')} | {filtered[i].get('source')}",key='ux20_detail')
  st.dataframe(pd.DataFrame(source_trace(filtered[selected_row])),hide_index=True,use_container_width=True)
 st.download_button('Altı sayfalı satın alma Excel raporu',excel_report(analysis_results,analysis_volumes,summary,quality_records,filtered),file_name='Purchasing_Intelligence_V20.xlsx',mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
 st.subheader('Data Extraction kontrolleri')
 if issues:st.dataframe(pd.DataFrame(issues),hide_index=True,use_container_width=True)
 else:st.success('Kayıtlı kontrol notu yok. Bu, verilerin nihai olarak doğrulandığı anlamına gelmez.')
 st.subheader('Data Standardization kontrolleri')
 if standard_issues:st.dataframe(pd.DataFrame(standard_issues),hide_index=True,use_container_width=True)
 else:st.success('Standartlaştırma kontrol notu yok. Bu, kayıtların doğrulandığı anlamına gelmez.')
 payload={'reports':reports,'records':records,'standardized_records':standardized,'matched_records':classified,'match_candidates':pairs,'match_reviews':match_reviews,'match_summary':summary,'purchasing_comparison':analysis_results,'annual_volumes':analysis_volumes,'validated_offers':analysis_offers,'analytics_reviews':analysis_issues,'issues':issues,'standardization_issues':standard_issues,'quality_records':quality_records,'quality_issues':quality_issues,'detailed_price_comparison':detailed_results,'detailed_price_issues':detailed_issues}
 st.download_button('📥 Ham veri + kaynak hücre raporu (JSON)',json.dumps(payload,ensure_ascii=False,default=str,indent=2).encode('utf-8'),file_name='purchasing_stage2_extraction.json',mime='application/json')
 if st.button('Tüm oturum verilerini temizle'):
  st.session_state.sources_stage2={};st.rerun()

st.divider()
st.caption('Stage 6: Business Intelligence. Yalnızca doğrulanmış satın alma sonuçları dashboard üzerinde gösterilir.')
