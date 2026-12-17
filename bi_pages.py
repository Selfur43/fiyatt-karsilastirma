"""Five Streamlit BI views over prevalidated analytics results."""
import io
import pandas as pd
import plotly.express as px
import streamlit as st
from business_intelligence import filtered_results,kpis,supplier_summary,material_summary,volume_summary,quality_summary

def table(rows):return pd.DataFrame(rows) if rows else pd.DataFrame()
def fmt(v):return f'{float(v):,.2f}'
def chart(df,**kwargs):
    if not df.empty:st.plotly_chart(px.bar(df,**kwargs),use_container_width=True)
    else:st.info('Seçili filtrelerde doğrulanmış veri yok.')

def render_dashboard(results,volumes,offers,reviews,reports,raw,standardized,classified,quality_records):
    st.markdown('''<style>.block-container{padding-top:1rem}.stMetric{background:#142b48;border:1px solid #34506b;border-radius:12px;padding:14px}.stMetric label{color:#d5e3f5!important}.stMetric [data-testid="stMetricValue"]{color:#fff!important}</style>''',unsafe_allow_html=True)
    st.title('Purchasing Intelligence | BI Center')
    st.caption('Sadece doğrulanmış satın alma senaryoları. Potansiyel tasarruf gerçekleşmiş kazanç değildir.')
    df=table(results);vf=volume_summary(volumes)
    materials=sorted(df.material.dropna().unique()) if not df.empty else []
    suppliers=sorted(df.alternative_supplier.dropna().unique()) if not df.empty else []
    years=sorted(df.year.dropna().unique()) if not df.empty else []
    with st.container(border=True):
        c1,c2,c3,c4=st.columns([2,2,1,1])
        with c1:m=st.multiselect('Material',materials,default=materials,key='bi19_material')
        with c2:s=st.multiselect('Supplier',suppliers,default=suppliers,key='bi19_supplier')
        with c3:y=st.multiselect('Year',years,default=years,key='bi19_year')
        with c4:positive=st.toggle('Positive only',False,key='bi19_positive')
    view=filtered_results(results,materials=m,suppliers=s,years=y,positive_only=positive)
    tabs=st.tabs(['Executive Overview','Material Price Comparison','Supplier Analysis','Annual Volume Analysis','Data Quality Center'])
    with tabs[0]:
        metric=kpis(view)
        cards=st.columns(6)
        values=[('Total Annual Spend',fmt(metric['current_spend_eur'])+' €'),('Potential Annual Savings',fmt(metric['potential_saving_eur'])+' €'),('Savings %','N/A' if metric['weighted_saving_pct'] is None else fmt(metric['weighted_saving_pct'])+'%'),('Materials Analyzed',metric['materials']),('Suppliers Compared',metric['alternatives']),('Verified Records %',fmt(100*sum(r.get('identity_status')=='VERIFIED' for r in classified)/len(classified))+'%' if classified else 'N/A')]
        for col,(label,value) in zip(cards,values):col.metric(label,value)
        left,right=st.columns(2)
        with left:chart(material_summary(view).head(10),x='material',y='annual_potential_saving_eur',color='alternative_supplier',title='Top 10 material opportunities')
        with right:chart(supplier_summary(view),x='alternative_supplier',y='potential_saving_eur',title='Savings by supplier')
        left,right=st.columns(2)
        with left:
            spend=pd.DataFrame([{'Scenario':'Current','EUR':float(metric['current_spend_eur'])},{'Scenario':'Alternative','EUR':float(metric['alternative_spend_eur'])}])
            chart(spend,x='Scenario',y='EUR',color='Scenario',title='Current vs alternative annual cost')
        with right:
            selected=vf[vf.material.isin(m)] if not vf.empty else vf
            chart(selected,x='material',y='annual_volume',color='volume_status',title='Annual volume by material')
    with tabs[1]:
        st.subheader('Material Price Comparison')
        query=st.text_input('Material Code / Name search',key='bi19_search')
        subset=view[view.material.astype(str).str.contains(query,case=False,regex=False)] if query and not view.empty else view
        if not subset.empty:
            material=st.selectbox('Material drill-down',sorted(subset.material.unique()),key='bi19_drill')
            detail=subset[subset.material==material].copy()
            chart(detail,x='alternative_supplier',y='alternative_eur_per_pc',color='alternative_supplier',title='Alternative EUR/PCS')
            best=detail.sort_values(['alternative_eur_per_pc','alternative_supplier']).iloc[0]
            st.success(f"Lowest eligible alternative: {best['alternative_supplier']} | {fmt(best['alternative_eur_per_pc'])} EUR/PCS")
            st.dataframe(detail.astype(str),hide_index=True,use_container_width=True)
            st.caption('Kaynak dosyası ve hücreler detay tablosunda gösterilir.')
        else:st.info('Eşleşen malzeme yok.')
    with tabs[2]:
        st.subheader('Supplier Analysis')
        suppliers_df=supplier_summary(view)
        chart(suppliers_df,x='alternative_supplier',y='potential_saving_eur',title='Annual savings by supplier')
        if not view.empty:
            avg=view.groupby('alternative_supplier',as_index=False).difference_pct.mean().rename(columns={'difference_pct':'average_price_difference_pct'})
            st.dataframe(suppliers_df.merge(avg,on='alternative_supplier').astype(str),hide_index=True,use_container_width=True)
            st.dataframe(material_summary(view).astype(str),hide_index=True,use_container_width=True)
        else:st.info('Onaylı tedarikçi karşılaştırması yok.')
    with tabs[3]:
        st.subheader('Annual Volume Analysis')
        if not vf.empty:
            years_all=sorted(vf.year.dropna().unique())
            vy=st.multiselect('Volume years',years_all,default=years_all,key='bi19_volume_year')
            vv=vf[vf.year.isin(vy)]
            if m:vv=vv[vv.material.isin(m)]
            chart(vv,x='year',y='annual_volume',color='volume_status',title='Actual vs projected annual volume')
            chart(vv,x='supplier',y='annual_volume',color='volume_status',title='Supplier annual volumes')
            annual=vv.copy()
            annual['annual_volume']=pd.to_numeric(annual['annual_volume'],errors='coerce')
            annual=annual.groupby('year',as_index=False).annual_volume.sum().sort_values('year')
            annual['YoY %']=annual.annual_volume.pct_change()*100
            st.dataframe(annual.astype(str),hide_index=True,use_container_width=True)
            st.dataframe(vv.astype(str),hide_index=True,use_container_width=True)
        else:st.info('Onaylı hacim verisi yok.')
    with tabs[4]:
        st.subheader('Data Quality Center')
        q=quality_summary(reports,raw,standardized,classified,reviews)
        st.dataframe(pd.DataFrame([q]),hide_index=True,use_container_width=True)
        counts=pd.Series([r.get('quality_status','UNKNOWN') for r in quality_records],dtype='str').value_counts().rename_axis('Status').reset_index(name='Count')
        chart(counts,x='Status',y='Count',color='Status',title='Validation statuses')
        if reviews:
            rev=pd.DataFrame(reviews)
            if 'reason' in rev.columns:
                chart(rev.groupby('reason',as_index=False).size().rename(columns={'size':'Count'}).sort_values('Count',ascending=False).head(15),x='reason',y='Count',title='Top validation blockers')
            st.dataframe(rev.astype(str),hide_index=True,use_container_width=True)
        if quality_records:st.dataframe(pd.DataFrame(quality_records).astype(str),hide_index=True,use_container_width=True)
    with st.container(border=True):
        st.subheader('Export current filters')
        bio=io.BytesIO()
        with pd.ExcelWriter(bio,engine='openpyxl') as writer:
            for name,frame in [('Comparison',view),('Suppliers',supplier_summary(view)),('Materials',material_summary(view)),('Volumes',vf),('Review',table(reviews)),('Quality',table(quality_records))]:
                (frame.astype(str) if not frame.empty else frame).to_excel(writer,sheet_name=name,index=False)
        st.download_button('Download Excel report',bio.getvalue(),file_name='Purchasing_BI_Report.xlsx',mime='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
