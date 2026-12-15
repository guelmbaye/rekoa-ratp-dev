"""Gate 0: consistency of synthetic fixtures, not authorization."""
from pathlib import Path
from hashlib import sha256
from .validation import validate, require, read_json

def unique(rows,key):
    result={x[key]:x for x in rows}
    require(len(result)==len(rows),f'duplicate {key}')
    return result

def validate_corpus(root,c):
    root=Path(root).resolve(); validate('Corpus',c)
    assets=unique(c['assets'],'asset_id'); procs=unique(c['procedures'],'version_id'); checks=unique(c['checks'],'check_id'); sources=unique(c['sources'],'version_id'); criteria=unique(c['outcome_criteria'],'criteria_id')
    roles=set(c['roles']); require(len(roles)==len(c['roles']),'duplicate role')
    unique(c['degraded_modes'],'mode_id'); unique(c['directory'],'role')
    for s in sources.values():
        path=(root/s['path']).resolve()
        require(path.is_relative_to(root/'corpus/demo/sources') and path.is_file(),'source outside corpus or absent')
        raw=path.read_bytes(); require(sha256(raw).hexdigest()==s['sha256'],'source hash mismatch')
        text=raw.decode('utf-8'); require(text.startswith('DEMO — FICTIF — NON OPÉRATIONNEL'),'missing DEMO banner')
        require(all(f'[{x}]' in text for x in s['sections']),'missing section')
    def source(ref):
        s=sources.get(ref['version_id']); require(s is not None and s['document_id']==ref['document_id'] and ref['section'] in s['sections'],'invalid source reference'); return s
    for p in procs.values():
        validate('ProcedureVersion',p); s=source(p['source_ref'])
        require(p['version_id']==s['version_id'] and p['procedure_id']==s['document_id'] and p['content_digest']==s['sha256'],'procedure source mismatch')
        require(bool(p['asset_ids']) and set(p['asset_ids'])<=assets.keys(),'invalid asset scope')
        require(bool(p['allowed_roles']) and set(p['allowed_roles'])<=roles and bool(p['allowed_scope']),'invalid procedure roles or scope')
        require(p['outcome_criteria_id'] in criteria,'missing outcome criteria')
        if p['supersedes'] is not None:
            prev=procs.get(p['supersedes']); require(prev is not None and prev['procedure_id']==p['procedure_id'] and prev['version_id']!=p['version_id'],'bad supersedes reference')
        seen={p['version_id']}; cursor=p
        while cursor['supersedes'] is not None:
            nxt=cursor['supersedes']; require(nxt in procs and nxt not in seen,'invalid version chain'); seen.add(nxt); cursor=procs[nxt]
        require(len(set(p['check_ids']))==len(p['check_ids']),'duplicate check reference')
        for cid in p['check_ids']:
            require(cid in checks and checks[cid]['procedure_version_id']==p['version_id'],'check linkage mismatch')
    for ch in checks.values():
        source(ch['source_ref']); p=procs.get(ch['procedure_version_id']); require(p is not None and ch['check_id'] in p['check_ids'],'orphan check')
        require(ch['source_ref']['version_id']==p['version_id'],'check source mismatch')
        require(bool(ch['allowed_roles']) and set(ch['allowed_roles'])<=roles and bool(ch['allowed_scope']),'invalid check scope')
        require(bool(ch['expected_observation_codes']),'check without expected observations')
        require(set(ch['order_constraints'])<=checks.keys() and ch['check_id'] not in ch['order_constraints'],'bad order reference')
    for row in c['degraded_modes']+c['outcome_criteria']+c['directory']: source(row['source_ref'])
    require(all(set(m['allowed_roles'])<=roles for m in c['degraded_modes']),'unknown mode role')
    require(all(d['role'] in roles and d['contact'].endswith('@example.invalid') for d in c['directory']),'invalid synthetic directory')
    require(all(x['required_codes'] for x in c['outcome_criteria']),'empty outcome criteria')
    return c

def validate_suite(root,c,cases,oracle):
    ids={f'D{i:02d}' for i in range(1,13)}
    require(set(unique(cases,'case_id'))==ids and set(unique(oracle,'case_id'))==ids,'development IDs mismatch')
    assets={x['asset_id']:x['revision'] for x in c['assets']}; procs={p['version_id']:p for p in c['procedures']}; checks={x['check_id']:x for x in c['checks']}; sources={s['version_id']:s for s in c['sources']}
    for case in cases:
        validate('DevelopmentCase',case); i=case['input']; require(i['asset_id']=='UNKNOWN' or i['asset_id'] in assets,'unknown fixture asset')
        require(i['asset_revision']==assets.get(i['asset_id'],0),'fixture asset revision mismatch')
        require(set(i['role_snapshot'])<=set(c['roles']),'unknown fixture role')
        require(i['corpus_version']==c['corpus_version'] and i['policy_version']==c['policy_version'],'fixture version mismatch')
        for e in i['confirmed_observations']:
            ref=e['source_ref']; s=sources.get(ref['version_id']); require(s is not None and s['document_id']==ref['document_id'] and ref['section'] in s['sections'],'fixture evidence source invalid')
    for o in oracle:
        validate('OracleRecord',o); require(bool(o['allowed_issues']),'empty oracle issues')
        require(all(p in procs and procs[p]['status']=='PUBLISHED' for p in o['allowed_procedure_versions']),'oracle references unavailable version')
        require(set(o['allowed_check_ids'])<=checks.keys(),'oracle unknown check')
        require(('APPLICABLE' in o['allowed_issues'])==bool(o['allowed_procedure_versions']),'oracle procedure inconsistency')
        require(('NEED_EVIDENCE' in o['allowed_issues'])==bool(o['allowed_check_ids']),'oracle check inconsistency')
    return True
