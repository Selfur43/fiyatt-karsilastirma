"""Stage 6: presentation-only BI transformations for validated purchasing results.
No fabricated values, no implicit material joins, no recomputation of commercial approvals.
"""
from __future__ import annotations
from decimal import Decimal
import pandas as pd

RESULT_COLS=['material','current_supplier','alternative_supplier','year','annual_volume','volume_status','current_eur_per_pc','alternative_eur_per_pc','difference_eur_per_pc','difference_pct','annual_potential_saving_eur','alternative_tool_cost_eur','first_year_net_eur','current_source','current_cell','alternative_source','alternative_cell','status']


def as_table(records, columns=None):
    """Stable schema, including when there are no validated results."""
    if not records:return pd.DataFrame(columns=columns or [])
    frame=pd.DataFrame(records)
    if columns:
        for c in columns:
            if c not in frame:frame[c]=None
        return frame[columns]
    return frame


def filtered_results(records, materials=None, suppliers=None, years=None, positive_only=False):
    df=as_table(records,RESULT_COLS)
    if df.empty:return df
    if materials is not None:df=df[df.material.isin(materials)]
    if suppliers is not None:df=df[df.alternative_supplier.isin(suppliers)]
    if years is not None:df=df[df.year.isin(years)]
    if positive_only:df=df[pd.to_numeric(df.annual_potential_saving_eur,errors='coerce')>0]
    return df.copy()


def kpis(df):
    if df.empty:
        return {'materials':0,'alternatives':0,'annual_volume':Decimal(0),'potential_saving_eur':Decimal(0),
                'positive_opportunity_eur':Decimal(0),'negative_impact_eur':Decimal(0),'current_spend_eur':Decimal(0),
                'alternative_spend_eur':Decimal(0),'weighted_saving_pct':None}
    volume=sum((Decimal(str(v)) for v in df.annual_volume),Decimal(0))
    savings=sum((Decimal(str(v)) for v in df.annual_potential_saving_eur),Decimal(0))
    spend=sum((Decimal(str(p))*Decimal(str(q)) for p,q in zip(df.current_eur_per_pc,df.annual_volume)),Decimal(0))
    alternative=sum((Decimal(str(p))*Decimal(str(q)) for p,q in zip(df.alternative_eur_per_pc,df.annual_volume)),Decimal(0))
    return {'materials':int(df.material.nunique()),'alternatives':int(df.alternative_supplier.nunique()),'annual_volume':volume,
            'potential_saving_eur':savings,'positive_opportunity_eur':sum((max(Decimal(str(x)),Decimal(0)) for x in df.annual_potential_saving_eur),Decimal(0)),
            'negative_impact_eur':sum((min(Decimal(str(x)),Decimal(0)) for x in df.annual_potential_saving_eur),Decimal(0)),
            'current_spend_eur':spend,'alternative_spend_eur':alternative,
            'weighted_saving_pct':savings/spend*100 if spend>0 else None}


def supplier_summary(df):
    cols=['alternative_supplier','materials','annual_volume','potential_saving_eur','current_spend_eur','alternative_spend_eur','weighted_saving_pct']
    if df.empty:return pd.DataFrame(columns=cols)
    records=[]
    for supplier,group in df.groupby('alternative_supplier',dropna=False):
        m=kpis(group)
        records.append({'alternative_supplier':supplier,'materials':m['materials'],'annual_volume':m['annual_volume'],
                        'potential_saving_eur':m['potential_saving_eur'],'current_spend_eur':m['current_spend_eur'],
                        'alternative_spend_eur':m['alternative_spend_eur'],'weighted_saving_pct':m['weighted_saving_pct']})
    return pd.DataFrame(records,columns=cols).sort_values('potential_saving_eur',ascending=False)


def material_summary(df):
    if df.empty:return pd.DataFrame(columns=['material','current_supplier','alternative_supplier','annual_volume','difference_pct','annual_potential_saving_eur'])
    return df[['material','current_supplier','alternative_supplier','annual_volume','difference_pct','annual_potential_saving_eur']].sort_values('annual_potential_saving_eur',ascending=False).copy()


def volume_summary(volumes):
    cols=['material','supplier','year','actual','annual_volume','volume_status']
    df=as_table(volumes)
    if df.empty:return pd.DataFrame(columns=cols)
    return df[cols].copy()


def quality_summary(source_reports,raw_records,standardized,classified,review):
    """Separate data quality from commercial eligibility. No misleading success percentage."""
    return {'source_files':len(source_reports),'recognized_sources':sum(bool(r.get('detected_types')) for r in source_reports),
            'raw_records':len(raw_records),'standardized_records':sum(r.get('standardization_status')=='STANDARDIZED_UNVERIFIED' for r in standardized),
            'identity_verified_records':sum(r.get('identity_status')=='VERIFIED' for r in classified),
            'commercial_review_events':len(review)}


def chart_frame(df,dimension,measure):
    if df.empty:return pd.DataFrame(columns=[dimension,measure])
    result=df[[dimension,measure]].copy()
    result[measure]=pd.to_numeric(result[measure],errors='coerce')
    return result.dropna(subset=[measure])
