"""Read-only historical training dossiers based on attributed public paraphrases.
No real PCM ticket, no operational import, no automatic observations or rights.
Only use a disposable demo database. Existing G5e4 routes and policy remain unchanged.
"""
from pathlib import Path
import sys,json,hashlib
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.verify_gate6b0 import load
from packages.contracts.validation import canonical_digest
from packages.retrieval.ranking import segment

CASE_IDS=('PUB-CASA-20250505','PUB-CASA-20251218','PUB-CASA-20260208','PUB-CASA-20261113')
LIMITS={
 'PUB-CASA-20250505':'Identifiant exact de rame, procédure approuvée et preuve de réparation finale non établis.',
 'PUB-CASA-20251218':'Identifiant exact de rame, durée complète et preuve de remise en service complète non établis.',
 'PUB-CASA-20260208':'Reprise annoncée ; réception technique, signataire du PV et identifiant exact de l’équipement non établis.',
 'PUB-CASA-20261113':'Identifiant exact de l’équipement, habilitations, procédure applicable et preuve de réparation finale non établis.'}

def cases():
    docs,_,_,_=load();by={d['document_id']:d for d in docs};out=[]
    for key in CASE_IDS:
        d=by[key]; refs=segment(d)
        if d['authorization'] is not False or d['content_type']!='ATTRIBUTED_PARAPHRASE_NOT_ORIGINAL':raise ValueError('public boundary')
        date=d['publication_date']; iid='HIST-'+date.replace('-','');info='INFO-HIST-'+date.replace('-','')
        # Preserve source wording exactly, including uncertainty. The surrounding label is our own.
        footer='\n\nSource publique : '+d['publisher']+' — '+date+'\n'+d['url']+'\nTexte : reformulation attribuée, pas le document original.\nLimites de ce dossier : '+LIMITS[key]+'\nSimulation de consultation ; aucune autorisation ni preuve interne.'
        report='RECONSTITUTION HISTORIQUE — PAS UN TICKET PCM RÉEL\n\n'+d['text']+footer
        # Add a separate metadata section to the information-only copy. Existing sections unchanged.
        meta='S'+str(len(refs)+1);body=d['text'].rstrip('\n')+'\n\n['+meta+']\n'+footer.strip()+'\nEmpreinte de la reformulation source : '+d['sha256']+'\n'
        out.append(dict(id=iid,source_id=key,source_sha256=d['sha256'],references=[{'section':b['source_ref']['section'],'excerpt_sha256':b['excerpt_sha256']} for b in refs],report=report,document={'document_id':info,'version_number':1,'title':'Reconstitution publique Casablanca — '+date,'allowed_roles':['R-A'],'text':body,'synthetic_only':True}))
    return out

def seed(service,app,tokens):
    with service.db.transaction() as c: before=canonical_digest(service.knowledge.manifest(c))
    actor='HISTORY-A';old=service.provision(actor,['R-A'],['READ','CHECK','GUIDE']); receipts=[]
    for case in cases():
        iid=case['id'];service.create(old,'CREATE-'+iid,{'incident_id':iid,'report':case['report']});r=service.command(old,iid,'begin','BEGIN-'+iid,{'expected_revision':0})
        decision=service.evaluate(old,iid,{'expected_revision':r['revision']})
        if decision['issue']!='ESCALATE' or decision['applicable_procedure_version'] is not None or decision['next_check_id'] is not None:raise ValueError('historical authorization boundary')
        v=app.state.information.create(tokens['AUTHOR-A'],case['document']);vid=v['version_id']
        for rev,(action,role) in enumerate((('submit','AUTHOR-A'),('approve','APPROVER-A'),('publish','PUBLISHER-A'))):
            v=app.state.information.action(tokens[role],vid,action,{'expected_revision':rev,'reason':'Simulation de gouvernance d’une reformulation publique — aucun agrément industriel'})
        if v['status']!='PUBLISHED':raise ValueError('publication')
        receipts.append({'incident_id':iid,'version_id':vid,'source_id':case['source_id'],'source_sha256':case['source_sha256'],'issue':decision['issue'],'reason_codes':decision['reason_codes'],'revision':r['revision'],'authorized_procedure':None,'authorized_check':None})
    with service.db.transaction() as c: after=canonical_digest(service.knowledge.manifest(c))
    if before!=after:raise ValueError('operational corpus changed')
    # Reprovision owner read-only, revoking seed credentials. No editing role exposed.
    reader=service.provision(actor,['R-A'],['READ'])
    for a in tokens:service.revoke(a)
    return reader,old,receipts
