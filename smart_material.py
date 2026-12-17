"""Three-level material matching: exact code, approved cross-code, name suggestions only."""
from __future__ import annotations
from collections import defaultdict
from difflib import SequenceMatcher
from data_standardization import material_code,material_name,compact

MASTER_FIELDS=['canonical_id','material_code','sap_code','drawing_number','material_name','material_class','approved']

def norm_code(value):
    return material_code(value)

def build_material_master(rows):
    """Build approved aliases and reject collisions. No guessing across code namespaces."""
    aliases=defaultdict(set); catalog={}; issues=[]
    for n,row in enumerate(rows,2):
        approved=str(row.get('approved','')).strip().upper() in {'YES','EVET','TRUE','1','APPROVED'}
        canonical=norm_code(row.get('canonical_id'))
        if not approved or not canonical:
            issues.append({'row':n,'reason':'NOT_APPROVED_OR_MISSING_CANONICAL'});continue
        name=material_name(row.get('material_name'))
        cls=material_name(row.get('material_class'))
        if canonical in catalog and (catalog[canonical]['material_name'] not in (None,name) or catalog[canonical]['material_class'] not in (None,cls)):
            issues.append({'row':n,'reason':'CANONICAL_METADATA_CONFLICT','canonical_id':canonical});continue
        catalog[canonical]={'canonical_id':canonical,'material_name':name,'material_class':cls}
        for column in ['material_code','sap_code','drawing_number']:
            code=norm_code(row.get(column))
            if code:aliases[code].add(canonical)
    valid={}
    for code,targets in aliases.items():
        if len(targets)==1:valid[code]=next(iter(targets))
        else:issues.append({'reason':'CODE_COLLISION','code':code,'canonical_ids':sorted(targets)})
    return valid,catalog,issues

def match_material(code,name,material_class,approved_aliases,catalog):
    """Exact raw-code match is an identity candidate; approved alias is verified."""
    code=norm_code(code)
    if not code:return {'level':0,'status':'REVIEW_REQUIRED','canonical_id':None,'reason':'MISSING_CODE'}
    if code in approved_aliases:
        canonical=approved_aliases[code];meta=catalog.get(canonical,{})
        if meta.get('material_name') and name and compact(meta['material_name'])!=compact(name):
            return {'level':2,'status':'REVIEW_REQUIRED','canonical_id':None,'reason':'NAME_CONFLICT','suggested_id':canonical}
        if meta.get('material_class') and material_class and compact(meta['material_class'])!=compact(material_class):
            return {'level':2,'status':'REVIEW_REQUIRED','canonical_id':None,'reason':'CLASS_CONFLICT','suggested_id':canonical}
        return {'level':2,'status':'VERIFIED','canonical_id':canonical,'reason':'APPROVED_CODE_ALIAS'}
    return {'level':1,'status':'CANDIDATE_ONLY','canonical_id':None,'reason':'EXACT_CODE_NEEDS_MASTER_CONFIRMATION','code':code}

def name_suggestions(name,material_class,catalog,limit=5,threshold=0.75):
    """Name similarity NEVER produces an approved mapping."""
    if not name:return []
    out=[]
    for cid,meta in catalog.items():
        if not meta.get('material_name'):continue
        score=SequenceMatcher(None,compact(name),compact(meta['material_name'])).ratio()
        if score<threshold:continue
        class_match=bool(material_class and meta.get('material_class') and compact(material_class)==compact(meta['material_class']))
        out.append({'canonical_id':cid,'score':round(score,4),'class_match':class_match,'status':'MANUAL_REVIEW'})
    return sorted(out,key=lambda r:(-r['score'],-int(r['class_match']),r['canonical_id']))[:limit]

def suggest_material_mappings(records,master_rows,threshold=0.75):
    aliases,catalog,issues=build_material_master(master_rows)
    suggestions=[]
    for row in records:
        result=match_material(row.get('material_code_std'),row.get('material_name_std'),row.get('material_class_std'),aliases,catalog)
        if result['status']=='VERIFIED':continue
        suggestions.append({'source_code':row.get('material_code_std'),'material_name':row.get('material_name_std'),
                            'source':row.get('source'),'source_cells':row.get('source_cells'),
                            'match_level':result['level'],'status':result['status'],'reason':result['reason'],
                            'suggestions':name_suggestions(row.get('material_name_std'),row.get('material_class_std'),catalog,threshold=threshold)})
    return suggestions,issues
