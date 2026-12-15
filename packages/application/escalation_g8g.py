"""G8f: attributed specialist packet, bound to existing synthetic transfer.
No inference, physical diagnosis, destination expansion or operational authority.
"""
from packages.application.workspace import WorkspaceService
from packages.application.technical_memory_g8g import TechnicalMemory
from packages.application.information import Information
from packages.application.service import fields, identifier, reject
from packages.contracts.validation import canonical_digest, require

from packages.application.escalation_g8f import EscalationService as PreviousEscalation

class EscalationService(PreviousEscalation):
    def prepared_dossier(self,b,actor,i,rev,target_role):
        s,dossier,_,at=WorkspaceService.prepared_dossier(self,b,actor,i,rev,target_role)
        # Only the immediately preceding revision can contribute live report content.
        # The single intervening event is the validated ESCALATION_PREPARED event.
        memory=TechnicalMemory(self,Information(self))
        c=self._connection(b)
        binding=memory.binding(c,b,actor,s)
        rows=memory.records(c,s['incident_id'])
        visible=[r for r in rows if r['binding']['actor_id']==actor.actor_id and r['binding']['entitlement_revision']==actor.entitlement_revision and set(r['roles']).intersection(actor.roles)]
        prior=dict(binding,incident_revision=rev-1) if binding else None
        latest=rows[-1] if rows else None
        current=latest if latest and latest in visible and prior and latest['binding']==prior else None
        projection=self.projection(b,actor,i)
        confirmed=[r for r in projection['evidence'] if r['context_current'] and r['status']=='ACTIVE' and r['human_confirmation'] and r['assertion_type']=='CONFIRMED' and not r['provenance_only']]
        ids={r['evidence_id'] for r in confirmed}
        checks=[{'check_id':e['payload']['check_id'],'evidence_id':e['payload']['evidence']['evidence_id'],'at':e['at']} for e in s['events'] if e['event_type']=='CHECK_CONFIRMED' and e['payload']['context_ref']==s['context']['context_ref'] and e['payload']['evidence']['evidence_id'] in ids]
        technical={'status':'NO_CURRENT_SAVED_ASSESSMENT','historical_visible_count':len(visible),'assessment':None}
        if current:
            a=current['assessment'];technical={'status':'ATTRIBUTED_REPORT_BEFORE_PREPARATION','historical_visible_count':len(visible)-1,'assessment':{'digest':current['digest'],'recorded_at':current['recorded_at'],'recorded_revision':prior['incident_revision'],'binding':prior,'reason':current['reason'],'observations':a['observations'],'states':a['states'],'handoff':a['handoff'],'next':a['next']}}
        # Persist the fact that an earlier visible safety notice exists, not stale
        # report content or a claim of clearance after context/publication changes.
        alerts=[{'digest':r['digest'],'recorded_revision':r['binding']['incident_revision'],'asset_id':r['binding']['asset_id'],'current_for_packet':r is current} for r in visible if r['assessment']['next']['kind']=='SAFETY_REVIEW']
        dossier.update(format='REKOA-DEMO-ESCALATION-v2',asset_id=s['asset_id'],context=s['context'],original_report={'text':s['report']['text'],'received_at':s['report']['received_at'],'classification':'HUMAN_REPORT_NOT_VERIFIED'},confirmed_documentary_evidence=confirmed,documentary_checks=checks,technical_report=technical,safety_notices=alerts,history={'status':'NOT_AUTOMATICALLY_LINKED','verified_repairs_inferred':0},cause_confirmed=False,physical_safety_verified=False,operational_authorization=False,delivery_verified=False,not_authorization=True)
        return s,dossier,canonical_digest(dossier),at
    @staticmethod
    def _connection(b):
        return b.db.c
    def export_escalation(self,token,iid,body):
        fields(body,('expected_revision','target_role','dossier_digest'))
        rev=body['expected_revision'];require(type(rev) is int and rev>=0,'invalid revision');identifier(body['target_role']);identifier(body['dossier_digest'])
        with self.db.transaction() as c:
            b=self.bound(c);actor,_=b.actor(c,token,'CHECK');i=b.load(c,iid,actor)
            if not self.allowed(c,iid,actor,'EXPORT'):reject(403,'EXPORT_GRANT_REQUIRED')
            if i.snapshot()['revision']!=rev:reject(409,'STALE_REVISION')
            _,d,h,_=self.prepared_dossier(b,actor,i,rev,body['target_role'])
            if h!=body['dossier_digest']:reject(409,'DOSSIER_DIGEST_MISMATCH')
            audit=self.audit(c,{'action':'LOCAL_ESCALATION_EXPORT','incident_id':iid,'actor_id':actor.actor_id,'revision':rev,'entitlement_revision':actor.entitlement_revision,'dossier_digest':h})
            return {'data':d,'sha256':h,'audit_digest':audit,'delivery_verified':False}
