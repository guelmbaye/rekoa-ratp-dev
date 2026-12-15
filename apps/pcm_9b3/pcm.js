'use strict';
const $=id=>document.getElementById(id), clear=id=>$(id).replaceChildren();
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=String(text);if(cls)n.className=cls;return n;}
function add(parent,tag,text,cls){const n=el(tag,text,cls);parent.append(n);return n;}
function btn(parent,text,fn,primary=false,id){const b=add(parent,'button',text,primary?'primary':'');b.type='button';if(id)b.id=id;b.addEventListener('click',()=>run(fn));return b;}
function field(parent,label,id,options){const l=add(parent,'label',label);l.htmlFor=id;const s=add(parent,'select');s.id=id;for(const [v,t] of options){const o=add(s,'option',t);o.value=v;}return s;}
const states={OPEN:'À qualifier',QUALIFYING:'Qualification en cours',PROCEDURE_APPLICABLE:'Parcours applicable',IN_PROGRESS:'Traitement en cours',PENDING_VERIFICATION:'Résultat à vérifier',RESOLVED_VERIFIED:'Résultat documentaire vérifié',CLOSED_UNVERIFIED:'Clôturé sans preuve',ESCALATED:'Escalade attestée'};
const issues={APPLICABLE:['Une procédure est applicable','Le serveur a validé les conditions et les habilitations.'],NEED_EVIDENCE:['Une observation reste nécessaire','Effectuez uniquement la vérification documentaire proposée.'],BLOCKED:['Poursuite bloquée','Une condition requise est fausse ou contradictoire.'],ESCALATE:['Une escalade est nécessaire','Aucune procédure ou vérification admissible dans le contexte actuel.']};
const guards={G01:'Intégrité et version',G02:'Périmètre',G03:'Habilitation',G04:'Conditions requises',G05:'Cohérence des preuves',G06:'Fraîcheur de la décision'};
const truth={TRUE:'Validée',FALSE:'Non satisfaite',UNKNOWN:'À établir',CONFLICT:'Contradictoire'};
const names={C1:'Référence équipement lisible (C1)',C2:'Fiche de suivi disponible (C2)',C3:'Dossier alternatif disponible (C3)',V1:'Preuve de résultat (V1)'};
function details(parent,title){const d=add(parent,'details',undefined,'technical');add(d,'summary',title);return d;}
function progress(){const p=$('progress');p.replaceChildren();if(!summary)return;const steps=['Signalement','Qualification','Diagnostic documentaire','Traitement documentaire','Résultat documentaire'];const diverted=summary.state==='ESCALATED'||summary.escalationPrepared;const verified=summary.state==='RESOLVED_VERIFIED';const ix={OPEN:0,QUALIFYING:decision?2:1,PROCEDURE_APPLICABLE:2,IN_PROGRESS:3,PENDING_VERIFICATION:4,RESOLVED_VERIFIED:4,CLOSED_UNVERIFIED:4,ESCALATED:2}[summary.state]??1;for(let i=0;i<steps.length;i++){const n=add(p,'div',undefined,'milestone '+(diverted?(i===2?'current':i<2?'done':'skipped'):verified?'documented':i===ix?'current':i<ix?'done':''));add(n,'span',(verified||i<ix)&&!(diverted&&i>=2)?'✓':i+1,'stepnum');add(n,'span',diverted&&i===2?'Escalade':steps[i]);if(diverted&&i>=3)add(n,'small','Non réalisé');if((diverted&&i===2)||(!verified&&!diverted&&i===ix))n.setAttribute('aria-current','step');}if(diverted)add(p,'p',summary.state==='ESCALATED'?'Escalade attestée (simulation) — incident non résolu.':'Escalade préparée — aucune transmission.','branch');if(verified)add(p,'p','Résultat documentaire vérifié sur preuve synthétique. Aucune remise en service attestée.','branch');if(summary.state==='CLOSED_UNVERIFIED')add(p,'p','Clôture sans preuve de résolution.','branch');}
function dashboard(){
 clear('metrics');clear('homecases');
 const groups=[['À qualifier',['OPEN','QUALIFYING']],['Parcours / traitement',['PROCEDURE_APPLICABLE','IN_PROGRESS']],['Résultat à vérifier',['PENDING_VERIFICATION']],['Résultat documentaire vérifié',['RESOLVED_VERIFIED']],['Escalade attestée',['ESCALATED']],['Clôture sans preuve',['CLOSED_UNVERIFIED']]];
 const counts=[['Dossiers accessibles',queue.length,'total'],...groups.map(([label,ss])=>[label,queue.filter(x=>ss.includes(x.state)).length,ss[0]])];
 for(const [label,n,kind] of counts){const c=add($('metrics'),'div',undefined,'panel metric');c.dataset.kind=kind;add(c,'p',label,'muted');add(c,'strong',n);}
 const sorted=[...queue].sort((a,b)=>{const rank=x=>{const i=groups.findIndex(g=>g[1].includes(x.state));return i<0?groups.length:i;};return rank(a)-rank(b)||a.incident_id.localeCompare(b.incident_id);});
 for(const x of sorted){const c=add($('homecases'),'div',undefined,'homecase');const id=add(c,'div',undefined,'homecase-id');add(id,'strong',x.incident_id);add(id,'small','Dossier de démonstration');const status=add(c,'span',states[x.state]||x.state,'status');status.dataset.state=x.state;btn(c,'Ouvrir le dossier',async()=>{switchPage('desk');await openCase(x.incident_id);},false);}
 if(!queue.length)add($('homecases'),'p','Aucun dossier accessible.');
}
async function directory(){const d=await api('/workspace/directory');clear('contacts');for(const x of d.contacts){const c=add($('contacts'),'div',undefined,'item');add(c,'h3',x.role+' · Contact fictif');const t=details(c,'Coordonnées documentaires');add(t,'pre',JSON.stringify(x,null,2));}if(!d.contacts.length)add($('contacts'),'p','Aucun contact autorisé.');}
function value(s){return s.value==='true'?true:s.value==='false'?false:null;}
function key(){return crypto.randomUUID();}
let identity=null, current=null, summary=null, decision=null, checkInfo=null, guide=null, preview=null, queue=[], busy=false, page='desk';
function notify(text,error=false){$('notice').textContent=text;$('notice').className=error?'error':'';}
async function api(path,body,method='POST'){
 const headers={'X-REKOA-Demo':'1'};if(body!==undefined){headers['Content-Type']='application/json';headers['Idempotency-Key']=key();}
 let res;try{res=await fetch(path,{method:body===undefined?'GET':method,headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',credentials:'same-origin'});}catch{throw Object.assign(new Error('Serveur inaccessible'),{offline:true});}
 let data;try{data=await res.json();}catch{throw Object.assign(new Error('Réponse serveur illisible'),{status:res.status});}
 if(!res.ok)throw Object.assign(new Error(data.code||'HTTP_'+res.status),{status:res.status});return data;
}
function invalidate(){decision=null;checkInfo=null;guide=null;preview=null;progress();clear('decision');clear('sources');add($('decision'),'p','Évaluation à actualiser. Aucune autorisation conservée.','muted');}
function logOut(){for(const f of $('create').elements)f.disabled=false;identity=null;current=null;summary=null;queue=[];invalidate();for(const id of ['queue','context','summary','evidence','documents','versions','metrics','homecases','contacts','progress'])clear(id);$('identity').textContent='';$('caseid').textContent='Sélectionnez un dossier';$('app').hidden=true;$('logout').hidden=true;$('login').hidden=false;$('token').value='';$('searchform').reset();$('create').reset();$('filter').value='';page='desk';}
function requestError(e){const messages={DEMO_CAPACITY:'Toutes les places de démonstration sont utilisées. Réessayez plus tard.',OPEN_RATE_LIMIT:'Trop de nouvelles sessions. Réessayez dans une minute.',AI_SESSION_LIMIT:'Limite IA de cette session atteinte. Poursuivez manuellement.',SESSION_ALREADY_OPEN:'Une session existe déjà. Actualisez la page pour la retrouver.',SESSION_BUSY:'Une requête est déjà en cours dans votre session. Réessayez après sa fin.',AI_BUSY_RETRY_OR_MANUAL:'IA locale utilisée par une autre requête. Réessayez après sa fin ou poursuivez manuellement.',DEMO_BUSY:'Démonstrateur momentanément occupé. Réessayez dans quelques instants.',SESSION_LIMIT:'Limite de requêtes de cette session atteinte. Déconnectez-vous.',RESET_LIMIT:'Limite de réinitialisations atteinte.',INVALID_INPUT:'Données invalides. Vérifiez les champs du formulaire.',IDENTIFIER_UNAVAILABLE:'Cet identifiant est déjà utilisé dans votre session.'};return messages[e.message]||(e.status===429?'Limite temporaire atteinte. Réessayez après la fin du traitement.':'Refus serveur / erreur : '+e.message);}
async function run(fn){if(busy)return;busy=true;$('app').setAttribute('aria-busy','true');$('demo-busy').hidden=false;try{await fn();}catch(e){invalidate();if(e.offline||e.status>=500){summary=null;for(const f of $('create').elements)f.disabled=true;for(const id of ['context','summary','evidence','sources','documents','versions','contacts','metrics','homecases','progress'])clear(id);clear('decision');add($('decision'),'p','Serveur indisponible : aucune action autorisée. Actualisez après rétablissement.','status warn');notify('Serveur indisponible. Traitement suspendu ; vérifiez l’état enregistré après rétablissement.',true);}else if(e.status===401){logOut();notify('Session absente ou expirée. Reconnectez-vous.',true);}else{notify(requestError(e),true);if(current&&page==='desk')try{await openCase(current,false);}catch{current=null;summary=null;clear('context');clear('evidence');clear('summary');}}}finally{busy=false;$('demo-busy').hidden=true;$('app').removeAttribute('aria-busy');}}
function switchPage(p){page=p;for(const id of ['desk','library','governance','home','directory'])$(id).hidden=id!==p;for(const [id,v] of [['navdesk','desk'],['navdocs','library'],['navgov','governance'],['navhome','home'],['navdirectory','directory']])$(id).setAttribute('aria-current',v===p?'page':'false');invalidate();}
function can(g){return identity?.grants.includes(g);}
function route(s=''){return '/incidents/'+encodeURIComponent(current)+(s?'/'+s:'');}
function ws(s=''){return '/workspace/incidents/'+encodeURIComponent(current)+(s?'/'+s:'');}
function renderQueue(){clear('queue');let q=$('filter').value.toLowerCase();for(const item of queue.filter(x=>(x.incident_id+' '+x.state).toLowerCase().includes(q))){const b=btn($('queue'),item.incident_id+' · '+item.state,()=>openCase(item.incident_id),false);b.className='case'+(current===item.incident_id?' active':'');b.setAttribute('aria-label',item.incident_id+' · '+item.state);if(current===item.incident_id)b.setAttribute('aria-current','true');b.replaceChildren(el('strong',item.incident_id),el('small',states[item.state]||item.state));}if(!$('queue').children.length)add($('queue'),'p','Aucun dossier accessible.','muted');}
async function list(){queue=(await api('/workspace/incidents')).incidents;for(const f of $('create').elements)f.disabled=!can('CHECK');renderQueue();dashboard();}
async function openCase(id,resetNotice=true){current=id;summary=null;invalidate();clear('context');clear('evidence');clear('summary');$('caseid').textContent=id;renderQueue();const s=await api(ws());summary=s;add($('summary'),'span',states[s.state]||s.state,'status');add(details($('summary'),'État technique'),'p',s.state,'muted');progress();add($('summary'),'p','Révision '+s.revision+' · '+s.access,'muted');if(s.access!=='OWNER'){add($('context'),'p','Résumé partagé en lecture seule.');clear('decision');add($('decision'),'p','Vous pouvez consulter le résumé de ce dossier.');return;}
 const data=await api(route());summary={...s,...data}; const e=await api(ws('evidence'));if(e.incident.revision!==data.revision)throw new Error('Révisions incohérentes : actualiser');renderContext();renderEvidence(e);if(['PROCEDURE_APPLICABLE','IN_PROGRESS','PENDING_VERIFICATION'].includes(data.state)&&can('GUIDE')){guide=await api('/pcm/incidents/'+encodeURIComponent(current)+'/guidance');if(guide.status==='CURRENT'&&guide.revision===data.revision){await displaySource(guide.version_id,guide.version_id==='DEMO-P02-v1'?'S1':'S3');renderGuide();}else{guide=null;renderReset();}}else {renderDecision();if(summary.state==='QUALIFYING'&&can('CHECK')){const e=await api('/pcm/incidents/'+encodeURIComponent(current)+'/escalation-status');if(e.revision!==summary.revision)throw new Error('Révision différente');if(e.status==='PREPARED'){summary.escalationPrepared=true;progress();await preparePreview();}else if(e.status==='STALE_OR_UNAVAILABLE'){add($('decision'),'p','Préparation obsolète ou indisponible : réévaluez le dossier.','muted');}}}if(resetNotice)notify('Dossier chargé depuis le serveur.');}
function renderContext(){const c=$('context');c.replaceChildren();add(c,'h3','Signalement original');add(c,'p',summary.report?.text||'—','reporttext');add(c,'h3','Équipement et périmètre');add(c,'p',(summary.asset_id==='UNKNOWN'?'Non confirmé':(summary.asset_id||'Non confirmé'))+' · '+(summary.context?.scope==='UNKNOWN'?'Non confirmé':(summary.context?.scope||'—')));if(summary.state==='OPEN'&&can('CHECK'))btn(c,'Démarrer la qualification',()=>command('begin'),true,'begin');if(summary.state==='QUALIFYING'&&can('CHECK')){const asset=field(c,'Équipement exact','asset',[['','Choisir un équipement'],['DEMO-A','DEMO-A'],['DEMO-B','DEMO-B']]);asset.value=['DEMO-A','DEMO-B'].includes(summary.asset_id)?summary.asset_id:'';const scope=field(c,'Périmètre','scope',[['','Choisir un périmètre'],['A','A'],['B','B']]);scope.value=['A','B'].includes(summary.context?.scope)?summary.context.scope:'';for(const f of [asset,scope])f.addEventListener('change',()=>{summary.escalationPrepared=false;invalidate();renderDecision();if($('evaluate'))$('evaluate').disabled=true;for(const b of document.querySelectorAll('#evidence button,#propose'))b.disabled=true;notify('Contexte modifié : confirmez le contexte avant une nouvelle évaluation.');});btn(c,'Confirmer le contexte',()=>{if(!asset.value||!scope.value){notify('Choisissez explicitement l’équipement et le périmètre.',true);return;}return command('context',{asset_id:asset.value,mode:'NORMAL',scope:scope.value});},false,'confirmcontext');add(c,'h3','Observation humaine');const code=field(c,'Observation','obscode',Object.entries(names).filter(([k])=>k!=='V1'));const v=field(c,'Valeur signalée','obsval',[['','Sélectionner une valeur'],['true','Vrai'],['false','Faux'],['null','Inconnu']]);btn(c,'Enregistrer le signalement',()=>{if(!['DEMO-A','DEMO-B'].includes(summary.asset_id)||!['A','B'].includes(summary.context?.scope)){notify('Confirmez d’abord le contexte.',true);return;}if(!v.value){notify('Choisissez explicitement la valeur signalée.',true);return;}return command('evidence',{evidence_id:'P-'+key(),code:code.value,value:value(v)});},false,'propose');}}
function renderEvidence(e){const p=$('evidence');p.replaceChildren();add(p,'h3','Observations et historique');add(p,'p','Référentiel '+e.corpus_version,'muted');for(const r of e.evidence){const n=add(p,'div',undefined,'item');n.dataset.evidenceKind=r.assertion_type;n.dataset.evidenceGroup=JSON.stringify([r.assertion_type,r.code,r.value,r.status,r.context_current,r.provenance_only,r.source_ref,r.context_ref]);n.dataset.evidenceCurrent=String(r.context_current&&r.status==='ACTIVE'&&!r.provenance_only);add(n,'strong',(names[r.code]||r.code)+' · '+(r.value===true?'Vrai':r.value===false?'Faux':'Inconnu'));add(n,'p',(r.assertion_type==='CONFIRMED'?'Confirmée par un humain':r.provenance_only?'Référence historique de l’extraction — non confirmable':r.assertion_type==='REPORTED'?'Signalement à vérifier':r.assertion_type==='OUTCOME_EVIDENCE'?'Preuve du résultat':r.assertion_type==='EXTRACTED'?'Extrait par l’IA':r.assertion_type)+' · '+(r.context_current?'Contexte courant':'Historique'),'muted');add(details(n,'Statut technique'),'p',r.assertion_type+' · '+r.status,'muted');add(n,'p',r.source_ref.version_id+' / '+r.source_ref.section,'muted');if(!r.provenance_only&&r.assertion_type==='REPORTED'&&r.status==='ACTIVE'&&r.context_current&&summary.state==='QUALIFYING'&&can('CHECK')&&!e.evidence.some(x=>x.assertion_type==='CONFIRMED'&&x.context_current&&x.code===r.code&&x.value===r.value)){btn(n,'Confirmer '+r.code,()=>command('confirmations',{proposal_id:r.evidence_id,evidence_id:'E-'+key(),event_id:'C-'+key(),reason:'Observation fictive revue'}),false);btn(n,'Rejeter',()=>command('reject-proposal',{proposal_id:r.evidence_id,reason:'Observation fictive rejetée'}));}if(r.assertion_type==='CONFIRMED'&&r.status==='ACTIVE'&&r.context_current&&summary.state==='QUALIFYING'&&can('CHECK'))btn(n,'Retirer '+r.code,()=>command('withdraw-confirmation',{evidence_id:r.evidence_id,reason:'Correction fictive'}));}if(!e.evidence.length)add(p,'p','Aucune preuve enregistrée.','muted');if(e.redacted_evidence_count)add(p,'p',e.redacted_evidence_count+' preuve(s) masquée(s) par les droits.','muted');const history=details(p,'Historique des décisions ('+e.decision_history.length+')');for(const d of e.decision_history){add(history,'p','R'+d.revision+' · '+d.issue+' · historique uniquement','muted');}btn(p,'Exporter le dossier contrôlé',async()=>{const data=await api(ws('export'),{expected_revision:summary.revision});const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});const a=el('a');a.href=URL.createObjectURL(blob);a.download=current+'-export.json';a.click();URL.revokeObjectURL(a.href);notify('Export contrôlé · SHA-256 '+data.sha256);},false,'export');}
async function displaySource(vid,section){const d=await api('/documents/'+encodeURIComponent(vid));const p=$('sources');p.replaceChildren();add(p,'h3',d.version_id);add(p,'p','Source publiée · '+section,'muted');const marker='['+section+']';const lines=d.text.split('\n');const start=lines.findIndex(x=>x.trim()===marker);if(start<0)throw new Error('Section documentaire introuvable');let end=lines.findIndex((x,i)=>i>start&&/^\[S\d+\]$/.test(x.trim()));if(end<0)end=lines.length;add(p,'pre',lines.slice(start,end).join('\n'));add(details(p,'Empreinte et intégrité'),'p','SHA-256 '+d.sha256,'muted');btn(p,'Consulter le document complet',async()=>{let full=p.querySelector('[data-full-document]');if(!full){full=details(p,'Document intégral');full.dataset.fullDocument='true';add(full,'pre',d.text);}full.open=true;});}
async function command(action,extra={}){const rev=summary.revision;invalidate();const r=await api(route(action),{expected_revision:rev,...extra});invalidate();await list();await openCase(current,false);notify('Dossier mis à jour · '+(states[r.state]||r.state)+' · Révision '+r.revision);return r;}
async function evaluate(){invalidate();const d=await api(route('evaluate'),{expected_revision:summary.revision});if(d.revision!==summary.revision)throw new Error('Révision différente');const refs=d.source_refs||[];let ref=refs[0];if(d.issue==='NEED_EVIDENCE'&&d.decision_id){checkInfo=await api('/pcm/incidents/'+encodeURIComponent(current)+'/check/'+encodeURIComponent(d.decision_id));if(checkInfo.revision!==summary.revision||checkInfo.check_id!==d.next_check_id)throw new Error('Vérification obsolète');ref=checkInfo.source_ref;}if(ref)await displaySource(ref.version_id,ref.section);decision=d;renderDecision();notify('Décision calculée par le serveur.');}
function renderDecision(){const p=$('decision');p.replaceChildren();progress();if(!summary)return;if(summary.state!=='QUALIFYING'){if(summary.state!=='RESOLVED_VERIFIED')add(p,'h3',states[summary.state]||summary.state);add(p,'p',summary.state==='RESOLVED_VERIFIED'?'Le serveur a enregistré le résultat documentaire sur preuve synthétique. Aucune remise en service attestée.':summary.state==='OPEN'?'Complétez la qualification pour commencer le diagnostic.':summary.state==='ESCALATED'?'Escalade attestée en simulation. Aucune livraison réelle ni résolution vérifiée.':summary.state==='CLOSED_UNVERIFIED'?'Clôture sans preuve de résolution.':'Consultez le dossier et ses preuves.');return;}if(!can('CHECK')){add(p,'p','Lecture seule.');return;}btn(p,'Évaluer le dossier',evaluate,true,'evaluate');if(!decision){add(p,'p','Lancez une évaluation à partir du contexte et des observations confirmées.','muted');return;}const d=decision;const msg=issues[d.issue]||[d.issue,'Consultez les détails.'];const hero=add(p,'div',undefined,'decision-hero '+(d.issue==='APPLICABLE'?'good':d.issue==='BLOCKED'?'bad':'warn'));add(hero,'h3',msg[0]);add(hero,'p',msg[1]);const tech=details(p,'Conditions et décision technique');add(tech,'span',d.issue,'status');add(tech,'p','R'+d.revision+' · '+(d.corpus_version||'—'),'muted');add(tech,'p',(d.reason_codes||[]).join(' · '));if(d.decision_id)add(tech,'p',d.decision_id,'muted');for(const g of d.guard_results||[])add(tech,'div',(guards[g.guard_id]||g.guard_id)+' · '+(truth[g.truth_state]||g.truth_state)+' — '+g.guard_id+' · '+g.truth_state+' · '+g.reason_code,'rule');if(d.issue==='NEED_EVIDENCE'&&d.next_check_id&&d.decision_id){add(p,'h3','Vérification autorisée · '+d.next_check_id);if(!checkInfo||!checkInfo.observation_codes.length)return;const codes=field(p,'Observation attendue','checkcode',checkInfo.observation_codes.map(x=>[x,names[x]||x]));const v=field(p,'Résultat de la vérification fictive','checkval',[['','Sélectionner un résultat'],['true','Vrai'],['false','Faux'],['null','Inconnu']]);btn(p,'Enregistrer la vérification',()=>{if(!v.value){notify('Choisissez explicitement le résultat.',true);return;}return command('checks/'+encodeURIComponent(d.next_check_id)+'/confirm',{decision_id:d.decision_id,code:codes.value,value:value(v),evidence_id:'E-'+key(),event_id:'C-'+key()});},true,'check');}else if(d.issue==='APPLICABLE'&&can('GUIDE')&&d.decision_id){add(p,'p','Procédure applicable, pas un ordre d’exécution.');btn(p,'Accepter le parcours documentaire',()=>command('accept',{decision_id:d.decision_id}),true,'accept');}else if(['ESCALATE','BLOCKED'].includes(d.issue)&&d.decision_id){btn(p,'Préparer l’escalade',async()=>{await command('escalations',{decision_id:d.decision_id});},true,'prepare');}}
async function preparePreview(){const p=$('decision');p.replaceChildren();const dir=await api('/workspace/directory');add(p,'h3','Escalade préparée — non transmise');if(!dir.contacts.length){add(p,'p','Aucun interlocuteur autorisé.');return;}const target=field(p,'Interlocuteur fictif','target',dir.contacts.map(x=>[x.role,x.role+' · DEMO']));btn(p,'Prévisualiser le dossier',async()=>{preview=await api(ws('transfer-preview'),{expected_revision:summary.revision,target_role:target.value});const n=$('decision');n.replaceChildren();add(n,'h3','Escalade préparée — non transmise');add(n,'p','Interlocuteur : '+preview.dossier.target_role+' · Dossier fictif');renderEscalationPacket(n,preview.dossier);const technical=details(n,'Contenu exact et empreinte du dossier');add(technical,'pre',JSON.stringify(preview.dossier,null,2));add(technical,'p','Empreinte : '+preview.dossier_digest,'muted');const pr=preview;btn(n,'Exporter le dossier d’escalade contrôlé',()=>exportEscalation(pr),false,'escalation-export');btn(n,'Confirmer l’attestation fictive',()=>runTransfer(pr),true,'transfer');},true,'preview');}
async function runTransfer(pr){const r=await api(ws('transfer'),{expected_revision:summary.revision,target_role:pr.dossier.target_role,dossier_digest:pr.dossier_digest,attested:true});invalidate();await list();await openCase(current,false);notify(r.transfer_status+' · Aucune livraison réelle vérifiée.');}
function renderReset(){clear('decision');add($('decision'),'p','Guidage obsolète ou indisponible.','status warn');if(can('GUIDE'))btn($('decision'),'Réinitialiser le guidage',()=>command('reset-guidance',{reason:'Réévaluation du contexte'}));}
function renderGuide(){const p=$('decision');p.replaceChildren();const g=guide;progress();add(p,'span',states[summary.state]||summary.state,'status good');add(p,'p','Guidage documentaire · '+g.version_id+' · R'+g.revision);const args={decision_id:g.decision_id};if(summary.state==='PROCEDURE_APPLICABLE')btn(p,'Démarrer le parcours',()=>command('guidance-start',args),true,'startguide');if(summary.state==='IN_PROGRESS'){if(g.next_step)btn(p,'Confirmer l’étape documentaire',()=>command('steps/'+g.next_step+'/confirm',args),true,'step');else btn(p,'Demander la vérification du résultat',()=>command('verification-request',args),true,'requestverification');}if(summary.state==='PENDING_VERIFICATION'){add(p,'h3','Preuve de résultat requise');const code=field(p,'Critère fictif','outcode',g.criteria_codes.map(x=>[x,names[x]||x]));const v=field(p,'Observation du résultat','outval',[['','Sélectionner un résultat'],['true','Vrai'],['false','Faux']]);add(p,'p','Source : '+g.criteria_ref.version_id+' / '+g.criteria_ref.section,'muted');add(p,'pre',g.criteria_text);add(details(p,'Empreinte du critère'),'p','SHA-256 '+g.criteria_sha256,'muted');btn(p,'Confirmer la preuve du résultat',()=>{if(!v.value){notify('Choisissez explicitement le résultat.',true);return;}return command('outcome-confirm',{...args,code:code.value,value:value(v),evidence_id:'E-'+key(),event_id:'C-'+key()});},true,'outcome');btn(p,'Vérifier et clôturer',()=>command('outcomes',args),false,'verify');btn(p,'Clôturer sans vérification',()=>command('close-unverified',{reason:'Résultat non établi'}));}btn(p,'Réinitialiser le guidage',()=>command('reset-guidance',{reason:'Réévaluation demandée'}));}
async function docs(){const q=$('query').value.trim();clear('documents');if(!q){const d=await api('/documents');add($('documents'),'p',d.corpus_version,'muted');for(const x of d.documents){const n=add($('documents'),'div',undefined,'item');add(n,'h3',x.version_id);add(n,'pre',x.text);}if(!d.documents.length)add($('documents'),'p','Aucun document publié accessible.');return;}const d=await api('/ai/retrieval?q='+encodeURIComponent(q));add($('documents'),'p',d.corpus_version+' · '+d.hits.length+' passage(s) · '+(d.retrieval_mode==='HYBRID_RRF'?'recherche hybride':'recherche lexicale'),'muted');add($('documents'),'p',({'REAL_LOCAL_INFERENCE':'Modèle local exécuté','EXACT_REFERENCE_LEXICAL':'Référence exacte : recherche lexicale','UNAVAILABLE_LEXICAL_FALLBACK':'Modèle indisponible : repli lexical','NOT_CONFIGURED':'Recherche sémantique non configurée','NO_AUTHORIZED_PASSAGES':'Aucun passage autorisé','FIXTURE_ONLY':'Vecteurs de test uniquement'})[d.semantic_status]||'Mode documentaire','muted');add($('documents'),'p',({'POSTGRES_FTS_PGVECTOR':'Moteur : PostgreSQL FTS + pgvector','POSTGRES_FTS':'Moteur : PostgreSQL FTS','EXACT_REFERENCE_PYTHON':'Moteur : référence exacte','PYTHON_FALLBACK':'Moteur : repli Python (SQL indisponible)','PYTHON_REFERENCE':'Moteur : référence Python'})[d.ranking_backend]||'Moteur : aucun passage','muted');if(!d.hits.length)add($('documents'),'p','Aucun passage pertinent dans le référentiel autorisé. Reformulez la recherche ou consultez la bibliothèque.');for(const x of d.hits){const n=add($('documents'),'div',undefined,'item');add(n,'h3',x.rank+' · '+x.source_ref.version_id+' / '+x.source_ref.section);add(n,'pre',x.exact_excerpt);add(n,'p','Pertinence : '+x.retrieval_channels.map(c=>c==='SEMANTIC'?'sémantique':'lexicale').join(' + '),'muted');add(n,'p','Source documentaire uniquement — aucune autorisation.','muted');const t=details(n,'Provenance et intégrité');add(t,'p','SHA-256 document : '+x.source_sha256);add(t,'p','SHA-256 extrait : '+x.excerpt_sha256);add(t,'p','Positions caractères : '+x.start_char+' – '+x.end_char);btn(n,'Consulter le document publié',async()=>{const source=await api('/documents/'+encodeURIComponent(x.source_ref.version_id));let a=n.querySelector('[data-full-document]');if(!a){a=details(n,'Document intégral');a.dataset.fullDocument='true';add(a,'pre',source.text);}a.open=true;});}}
async function gov(){const d=await api('/knowledge');clear('versions');for(const v of d.versions){const n=add($('versions'),'div',undefined,'item');add(n,'h3',v.version_id+' · '+v.lifecycle.status);add(n,'pre',v.text);add(n,'p',v.sha256,'muted');const a={DRAFT:['AUTHOR','submit'],IN_REVIEW:['APPROVE','approve'],APPROVED:['PUBLISH','publish'],PUBLISHED:['PUBLISH','withdraw']}[v.lifecycle.status];if(a&&can(a[0]))btn(n,a[1],async()=>{await api('/knowledge/'+encodeURIComponent(v.version_id)+'/'+a[1],{expected_revision:d.revision,reason:'Revue fictive explicite'});await gov();notify('Référentiel actualisé.');});}}
async function startDemoSession(entryCase=null){identity=await api('/pcm/session');$('token').value='';$('identity').textContent=identity.actor_id+' · '+identity.roles.join(', ');$('login').hidden=true;$('app').hidden=false;$('logout').hidden=false;$('demo-reset').hidden=false;$('navgov').hidden=true;$('create').hidden=!can('CHECK');$('create').parentElement.hidden=!can('CHECK');switchPage('home');await list();if(entryCase){switchPage('desk');await openCase(entryCase);}notify('Session individuelle ouverte.');}
$('loginform').addEventListener('submit',e=>{e.preventDefault();run(async()=>{const invitation=$('token').value.trim();$('token').value='';const r=await api('/demo/activate',{invitation,scenario:$('demo-scenario').value});await startDemoSession();});});
$('logout').addEventListener('click',()=>run(async()=>{await api('/demo/logout',{});logOut();notify('Session fermée côté serveur.');}));
$('demo-reset').addEventListener('click',()=>{if(busy)return;const role=window.prompt('Réinitialiser votre démonstration ? Saisissez 1 pour ascenseur, 2 pour escalator. Vos données fictives seront effacées.','1');if(role!=='1'&&role!=='2')return;run(async()=>{const r=await api('/demo/reset',{scenario:role==='1'?'elevator':'escalator'});logOut();await startDemoSession();});});
$('filter').addEventListener('input',renderQueue);$('create').addEventListener('submit',e=>{e.preventDefault();if(busy)return;if(!/^[A-Za-z0-9_.:-]{1,128}$/.test($('iid').value)){notify('Identifiant invalide : utilisez des lettres, chiffres, tirets, points, deux-points ou underscores, sans espace.',true);$('iid').focus();return;}if(!$('report').value.trim()){notify('Renseignez un signalement fictif.',true);$('report').focus();return;}run(async()=>{const r=await api('/incidents',{incident_id:$('iid').value,report:$('report').value});$('create').reset();await list();await openCase(r.incident_id);});});
$('navdesk').addEventListener('click',()=>run(async()=>{switchPage('desk');await list();if(current)await openCase(current);}));$('navdocs').addEventListener('click',()=>run(async()=>{switchPage('library');await docs();}));$('navgov').addEventListener('click',()=>run(async()=>{switchPage('governance');await gov();}));$('navhome').addEventListener('click',()=>run(async()=>{switchPage('home');await list();}));$('navdirectory').addEventListener('click',()=>run(async()=>{switchPage('directory');await directory();}));$('refresh').addEventListener('click',()=>run(async()=>{if(page==='desk'){await list();if(current)await openCase(current);}else if(page==='library')await docs();else if(page==='home')await list();else if(page==='directory')await directory();else await gov();}));$('searchform').addEventListener('submit',e=>{e.preventDefault();run(docs);});
// Local countdown is only a display safeguard; server revalidates every command.
setInterval(()=>{const t=decision?.valid_until||guide?.valid_until;if(!busy&&t&&Date.now()>=Date.parse(t)){invalidate();notify('Décision expirée. Actualisez le dossier.',true);}},1000);
// G5c2 — explicit human review. No client-side authority or generated operational advice.
const baseRenderContext=renderContext;
renderContext=function(){baseRenderContext();if(!summary||summary.state!=='QUALIFYING'||!can('CHECK'))return;
 const panel=add($('context'),'section',undefined,'ai-review');const manual=[...$('context').querySelectorAll('h3')].find(n=>n.textContent==='Observation humaine');if(manual)$('context').insertBefore(panel,manual);add(panel,'h3','Qualification assistée par IA');add(panel,'p','Analyse locale du signalement original. Propositions uniquement ; aucune preuve sans revue humaine.','muted');
 const same=()=>summary&&['DEMO-A','DEMO-B'].includes(summary.asset_id)&&['A','B'].includes(summary.context?.scope)&&$('asset')?.value===summary.asset_id&&$('scope')?.value===summary.context?.scope;
 const box=add(panel,'div');box.id='ai-review-result';
 const start=btn(panel,'Analyser le signalement',async()=>{if(!same()){notify('Confirmez le contexte avant l’analyse.',true);return;}const iid=current,rev=summary.revision;box.replaceChildren();add(box,'p','Analyse locale en cours… Le chargement du modèle peut prendre du temps.');box.setAttribute('role','status');
 const d=await api('/ai/incidents/'+encodeURIComponent(iid)+'/review-preview',{expected_revision:rev});box.replaceChildren();if(current!==iid||summary?.revision!==rev||!same()){add(box,'p','Contexte modifié : analyse écartée.');return;}
 if(!d.review_ticket){add(box,'p',(({'NO_EXPLICIT_CANDIDATES':'Aucun indice explicite admissible dans le signalement.','REPORT_OUTSIDE_EXTRACTION_SCOPE':'Signalement hors du périmètre d’extraction.','MODEL_NOT_CONFIGURED':'Modèle non configuré.','MODEL_ABSTAINED':'Le modèle local s’est abstenu.','MODEL_OR_OUTPUT_UNAVAILABLE':'Modèle ou sortie indisponible.'})[d.reason]||'Aucune proposition utilisable.')+' Poursuivez la qualification manuelle.');return;}
 add(box,'p',d.model_status==='REAL_LOCAL_LLM'?'Modèle local exécuté':'Modèle de test — simulation','status');const selections=[];
 for(const [index,p] of d.proposals.entries()){const n=add(box,'div',undefined,'item');add(n,'strong',(names[p.code]||p.code)+' · '+(p.value===true?'Vrai':p.value===false?'Faux':'Inconnu'));add(n,'blockquote',p.quote);if(p.divergent_candidates)add(n,'p',p.contradictory_candidates?'Contradiction : revue indispensable.':'Observations divergentes : revue indispensable.','status warn');const sel=field(n,'Votre décision','ai-choice-'+index,[['','Choisir'],['CONFIRM','Confirmer'],['REJECT','Rejeter'],['CORRECT','Corriger']]);const val=field(n,'Valeur corrigée','ai-value-'+index,[['','Choisir'],['true','Vrai'],['false','Faux'],['null','Inconnu']]);const vl=val.previousElementSibling;val.disabled=true;val.hidden=true;vl.hidden=true;sel.addEventListener('change',()=>{val.disabled=sel.value!=='CORRECT';val.hidden=val.disabled;vl.hidden=val.disabled;val.value='';});const reason=add(n,'input');reason.id='ai-reason-'+index;reason.maxLength=500;reason.placeholder='Motif obligatoire';const label=add(n,'label','Motif de la revue');label.htmlFor=reason.id;n.insertBefore(label,reason);selections.push({index,sel,val,reason});}
 btn(box,'Enregistrer la revue humaine',async()=>{if(!same()||current!==iid||summary.revision!==rev){notify('Contexte modifié : relancez l’analyse.',true);return;}const choices=[];for(const x of selections){if(!x.sel.value||!x.reason.value.trim()||(x.sel.value==='CORRECT'&&!x.val.value)){notify('Chaque proposition exige un choix explicite et un motif.',true);return;}choices.push({index:x.index,action:x.sel.value,reason:x.reason.value.trim(),...(x.sel.value==='CORRECT'?{value:value(x.val)}:{})});}await api('/ai/incidents/'+encodeURIComponent(iid)+'/review',{expected_revision:rev,review_ticket:d.review_ticket,choices});await list();await openCase(iid,false);notify('Revue enregistrée. Évaluez le dossier pour obtenir une nouvelle décision.');},true,'ai-review-submit');
 },true,'ai-analyze');panel.insertBefore(start,box);for(const f of [$('asset'),$('scope')])f.addEventListener('change',()=>{box.replaceChildren();start.disabled=true;});
};

const baseOpenCase=openCase;
openCase=async function(id,resetNotice=true){await baseOpenCase(id,resetNotice);if(!summary||summary.access!=='OWNER')return;const h=await api('/ai/incidents/'+encodeURIComponent(id)+'/reviews');if(h.revision!==summary.revision)throw new Error('Révision différente : actualisez');if(!h.reviews.length)return;const target=details($('evidence'),'Revues IA et extraits ('+h.reviews.length+')');for(const r of h.reviews){const n=add(target,'div',undefined,'item');add(n,'p',(r.model_id||'Modèle de test')+' · '+(r.current_context?'Contexte courant':'Historique'));for(const choice of r.choices){const p=r.proposals[choice.index];add(n,'blockquote',p.quote);add(n,'p',({CONFIRM:'Confirmée',REJECT:'Rejetée',CORRECT:'Corrigée'})[choice.action]+' — '+choice.reason,'muted');}add(details(n,'Intégrité de la revue'),'p',r.audit_digest);}};

// G5e4: separate namespaces, server-side permissions and lifecycle remain authoritative.
let kbMode='operational',govMode='operational';
const originalDocs=docs,originalGov=gov,originalLogout=logOut,originalSwitch=switchPage;
function kbTabs(mode){kbMode=mode;$('kb-op-panel').hidden=mode!=='operational';$('kb-info-panel').hidden=mode!=='information';for(const x of ['operational','information'])$('kb-'+x).setAttribute('aria-pressed',String(x===mode));clear('documents');clear('info-results');}
function govTabs(mode){govMode=mode;$('versions').hidden=mode!=='operational';$('info-governance').hidden=mode!=='information';for(const x of ['operational','information'])$('gov-'+x).setAttribute('aria-pressed',String(x===mode));clear('versions');clear('info-versions');$('info-import').hidden=!can('AUTHOR');}
function clearKnowledge(){clear('ai-center');clear('info-results');clear('info-versions');$('info-search').reset();$('info-import').reset();kbTabs('operational');govTabs('operational');}
logOut=function(){originalLogout();clearKnowledge();};
switchPage=function(p){clearKnowledge();originalSwitch(p);};
async function infoSearch(){clear('info-results');const q=$('info-query').value.trim();if(!q){add($('info-results'),'p','Saisissez une référence ou des mots-clés.','muted');return;}const r=await api('/information/search?q='+encodeURIComponent(q));const root=$('info-results');add(root,'p',r.hits.length+' passage(s) · Catalogue informatif · Recherche lexicale','muted');if(!r.hits.length)add(root,'p','Aucune information publiée accessible.');for(const h of r.hits){const n=add(root,'article',undefined,'item');add(n,'h3',h.title+' · '+h.source_ref.version_id+' / '+h.source_ref.section);add(n,'pre',h.exact_excerpt);add(n,'p','Information seulement — aucune autorisation.','muted');const d=details(n,'Provenance et intégrité');add(d,'p','SHA-256 document : '+h.source_sha256);add(d,'p','SHA-256 extrait : '+h.excerpt_sha256);add(d,'p','Positions : '+h.start_char+' – '+h.end_char);btn(n,'Consulter le document informatif',async()=>{clear('info-results');const v=await api('/information/documents/'+encodeURIComponent(h.source_ref.version_id));const a=add(root,'article',undefined,'item');add(a,'h3',v.title+' · '+v.version_id);add(a,'p','Information publiée uniquement — aucune autorisation.','kb-warning');add(a,'pre',v.text);btn(a,'Retour aux résultats',infoSearch);});}}
async function infoGovernance(){clear('info-versions');$('info-import').hidden=!can('AUTHOR');const r=await api('/information/governance');const root=$('info-versions');if(!r.versions.length)add(root,'p','Aucune version dans votre périmètre.');for(const v of r.versions){const n=add(root,'article',undefined,'item');add(n,'h3',v.title+' · '+v.version_id);add(n,'p',v.status+' · Révision '+v.revision+' · '+v.allowed_roles.join(', '),'status');add(n,'pre',v.text);add(n,'p','Auteur : '+v.author+' · Approbateur : '+(v.approver||'—')+' · Publicateur : '+(v.publisher||'—'),'muted');const a={DRAFT:['AUTHOR','submit','Soumettre à revue'],IN_REVIEW:['APPROVE','approve','Approuver'],APPROVED:['PUBLISH','publish','Publier'],PUBLISHED:['PUBLISH','withdraw','Retirer']}[v.status];if(a&&can(a[0])){const label=add(n,'label','Motif de la décision');const reason=add(n,'input');reason.id='reason-'+v.version_id;label.htmlFor=reason.id;reason.maxLength=500;btn(n,a[2],async()=>{if(!reason.value.trim()){notify('Motif obligatoire.',true);return;}clear('info-versions');await api('/information/governance/'+encodeURIComponent(v.version_id)+'/'+a[1],{expected_revision:v.revision,reason:reason.value.trim()});await infoGovernance();notify('Catalogue informatif actualisé.');},true);}btn(n,'Historique de cette version',async()=>{const h=await api('/information/governance/'+encodeURIComponent(v.version_id)+'/history');const d=details(n,'Historique attribué');d.open=true;for(const e of h.events)add(d,'p',e.action+' · '+e.actor_id+' · '+e.reason);});}}
docs=async function(){if(kbMode==='information')return infoSearch();return originalDocs();};
gov=async function(){if(govMode==='information')return infoGovernance();return originalGov();};
for(const mode of ['operational','information']){$('kb-'+mode).addEventListener('click',()=>run(async()=>{kbTabs(mode);await docs();}));$('gov-'+mode).addEventListener('click',()=>run(async()=>{govTabs(mode);await gov();}));}
$('info-search').addEventListener('submit',e=>{e.preventDefault();run(infoSearch);});
$('info-import').addEventListener('submit',e=>{e.preventDefault();run(async()=>{let b;try{b=JSON.parse($('info-json').value);}catch{notify('JSON invalide.',true);return;}clear('info-versions');await api('/information/import',b);$('info-import').reset();await infoGovernance();notify('Brouillon importé — non publié.');});});
// Remove results on refusal or network failure; never retain stale actionable cards.
const priorApi=api;api=async function(...args){try{return await priorApi(...args);}catch(e){clear('ai-center');clear('info-results');clear('info-versions');throw e;}};

// Move the existing review panel, preserving its handlers and server ticket logic.
const priorContext=renderContext,priorOpen=openCase;
renderContext=function(){clear('ai-center');priorContext();const panel=$('context').querySelector('.ai-review');if(panel)$('ai-center').append(panel);};
openCase=async function(...args){clear('ai-center');return priorOpen(...args);};

// G6b2b: training briefing only, never evidence or authorization.
const labDesign={"kind": "TRAINING_ONLY_NOT_INDUSTRIAL_PROCEDURES", "source": {"title": "Audit Report on the New York City Transit’s Efforts to Inspect and Repair Elevators and Escalators", "publisher": "NYC Comptroller", "date": "2017-05-01", "url": "https://comptroller.nyc.gov/reports/audit-report-on-the-new-york-city-transits-efforts-to-inspect-and-repair-elevators-and-escalators/", "facts": "Dans les dossiers examinés, les ordres de travail requis manquaient en moyenne pour un nouveau défaut sur quatre. L’audit a aussi constaté un suivi insuffisant des réparations.", "boundary": "Constats historiques sur NYCT, pas sur RATP Dev. Les exercices ci-dessous sont reconstruits et toutes les observations sont simulées."}, "cases": [{"id": "LAB-01", "title": "Ascenseur indisponible — dossier de suivi", "report": "EXERCICE FICTIF. Un ascenseur de station est signalé indisponible. La référence sur le dossier est lisible, mais la fiche de suivi n’a pas encore été retrouvée. La cause et la remise en service ne sont pas établies.", "goal": "Rattacher la bonne fiche de suivi au dossier, puis vérifier le résultat documentaire simulé.", "hypotheses": ["Fiche de suivi absente ou non retrouvée (C2 à établir).", "Référence de l’équipement mal rattachée (C1 à établir)."], "asset": "DEMO-A", "scope": "A"}, {"id": "LAB-02", "title": "Signalement réattribué — contexte changeant", "report": "EXERCICE FICTIF. Deux équipements de station ont des références proches. Une fiche de suivi est signalée, mais le rattachement initial pourrait être erroné. Aucun diagnostic technique confirmé.", "goal": "Évaluer le contexte A, passer au contexte B puis revenir à A ; ne jamais réutiliser une décision ni une preuve devenue historique.", "hypotheses": ["Le signalement est rattaché au mauvais équipement.", "La fiche appartient à un autre dossier."], "asset": "DEMO-A", "scope": "A"}, {"id": "LAB-03", "title": "Nouvelle indisponibilité — récidive possible", "report": "EXERCICE FICTIF. Un nouvel incident est signalé pour un équipement déjà suivi dans un exercice précédent. La fiche actuelle et la preuve du résultat restent à établir. Un retour de service passé ne garantit pas le résultat présent.", "goal": "Consulter l’historique de formation, établir de nouvelles preuves et refuser une clôture vérifiée sans preuve actuelle.", "hypotheses": ["Nouvelle indisponibilité sans cause établie.", "Récidive possible, à examiner ; aucune cause commune déduite."], "asset": "DEMO-A", "scope": "A", "prior": "LAB-PAST"}]};

const labOpen=openCase,labDashboard=dashboard,labLogout=logOut,labInvalidate=invalidate,labRenderEvidence=renderEvidence;
let labEvidence=null;
renderEvidence=function(e){labRenderEvidence(e);labEvidence=e;};
function labCondition(code){if(!labEvidence||labEvidence.incident.revision!==summary.revision)return "À établir";const values=new Set(labEvidence.evidence.filter(e=>e.code===code&&e.assertion_type==='CONFIRMED'&&e.status==='ACTIVE'&&e.context_current&&e.human_confirmation).map(e=>e.value));return values.has(true)&&values.has(false)?"Contradictoire":values.has(true)?"Vrai — confirmé":values.has(false)?"Faux — confirmé":"À établir";}
labDesign.cases.push({id:'LAB-ESC-01',title:'Escalator indisponible — signalement technique',goal:'Qualifier les mentions documentaires et préparer une escalade fictive.',hypotheses:['Anomalie de mouvement rapportée, cause non confirmée.'],asset:'DEMO-B',scope:'B'});
function labBrief(id){clear('lab-context');const spec=labDesign.cases.find(x=>x.id===id);if(!spec||!summary||summary.access!=='OWNER')return;const panel=add($('lab-context'),'section',undefined,'lab-brief');add(panel,'p','EXERCICE DOCUMENTAIRE — NON OPÉRATIONNEL','eyebrow');add(panel,'h3',spec.title);add(panel,'p',spec.goal);const h=details(panel,'Hypothèses de travail — non confirmées');for(const x of spec.hypotheses)add(h,'p',x);add(h,'p','Ces hypothèses ne sont ni un diagnostic technique ni une autorisation.','muted');add(panel,'h4','Conditions documentaires actuelles');for(const code of ['C1','C2'])add(panel,'p',names[code]+' : '+labCondition(code));add(panel,'p','Synthèse des preuves humaines visibles uniquement. La décision du serveur ci-dessous reste seule applicable à cet exercice.','muted');if(spec.prior&&queue.some(x=>x.incident_id===spec.prior))btn(panel,'Consulter le dossier antérieur (simulation)',()=>openCase(spec.prior));const src=details(panel,'Pourquoi cet exercice ? Audit public NYCT');add(src,'p',labDesign.source.facts);add(src,'p',labDesign.source.boundary);btn(src,'Consulter la source informative locale',async()=>{switchPage('library');kbTabs('information');$('info-query').value='INFO-AUDIT-MAINT-v1';await infoSearch();});}
openCase=async function(id,...args){clear('lab-context');await labOpen(id,...args);await labBrief(id);};
logOut=function(){labLogout();clear('lab-context');};
invalidate=function(){labInvalidate();labEvidence=null;clear('lab-context');};
dashboard=function(){labDashboard();for(const x of $('homecases').children){const id=x.querySelector('strong')?.textContent;const spec=labDesign.cases.find(v=>v.id===id);if(spec)add(x,'p',spec.title);else if(id==='LAB-AI-01')add(x,'p','Ascenseur — qualification assistée par IA (simulation)');}};
// A single workspace; capability is injected by the server at launch.
const aiMode=document.body.dataset.ai;
const labContext=renderContext;
renderContext=function(){labContext();const host=$('ai-center');host.hidden=true;
 if(aiMode==='off'||!summary||summary.state!=='QUALIFYING'||summary.access!=='OWNER'||!can('CHECK')||!['DEMO-A','DEMO-B'].includes(summary.asset_id)||!['A','B'].includes(summary.context?.scope)){clear('ai-center');return;}
 const panel=host.querySelector('.ai-review');if(!panel)return;
 const box=details(host,'Analyser le signalement avec l’IA locale');box.append(panel);host.hidden=false;
};

const labEvaluate=evaluate;evaluate=async function(){await labEvaluate();const e=await api(ws('evidence'));if(e.incident.revision!==summary.revision)throw new Error('Révision différente');labEvidence=e;await labBrief(current);};

// G6b2c — qualification suggestions are read-only and revision-bound.
// Every write still uses the existing explicit human command and G2 endpoints.
function focusField(id){const n=$(id);if(n){n.scrollIntoView({block:'center'});n.focus();}}
const assessmentLabels={SUPPORTED:'Soutenue',CONTRADICTED:'Contredite',CONFLICT:'Contradictoire',UNDETERMINED:'À établir'};
labBrief=async function(id){
 clear('lab-context');if(!summary||summary.access!=='OWNER'||!can('CHECK'))return;
 const rev=summary.revision;const path='/maintenance/incidents/'+encodeURIComponent(id);
 // G9b: the gateway admits one request per session. Do not overlap reads.
 const q=await api(path+'/qualification?revision='+rev);
 if(current!==id||summary?.revision!==rev||q.revision!==rev||page!=='desk')return;
 const h=await api(path+'/history?revision='+rev);
 if(current!==id||summary?.revision!==rev||q.revision!==rev||page!=='desk')return;
 const panel=add($('lab-context'),'section',undefined,'lab-brief');
 add(panel,'p','QUALIFICATION ADAPTATIVE · SIMULATION','eyebrow');
 const spec=labDesign.cases.find(x=>x.id===id);if(spec){add(panel,'h3',spec.title);add(panel,'p',spec.goal);}
 const next=q.next;panel.dataset.nextKind=next.kind;if(next.kind==='SERVER_WORKFLOW'){panel.classList.add('qualification-complete');}if(next.kind!=='SERVER_WORKFLOW'){add(panel,'h3',next.question);add(panel,'p',next.reason,'muted');}
 if(next.kind==='BEGIN')btn(panel,'Démarrer la qualification',()=>command('begin'),true,'adaptive-begin');
 if(next.kind==='IDENTIFY_CONTEXT')btn(panel,'Identifier l’équipement',()=>focusField('asset'),true,'adaptive-context');
 if(next.kind==='REPORT_C1'){
   const val=field(panel,'Observation documentaire disponible','adaptive-c1',[['','Sélectionner'],['true','Oui'],['false','Non'],['null','Inconnu']]);
   btn(panel,'Enregistrer le signalement',()=>{if(!val.value){notify('Choisissez une réponse.',true);return;}return command('evidence',{code:'C1',value:value(val),evidence_id:'P-'+key()});},true,'adaptive-report');
 }
 if(['REVIEW_REPORT','REVIEW_CONFLICT'].includes(next.kind))btn(panel,'Examiner les observations',()=>focusField('evidence-review-target'),true,'adaptive-review');
 if(next.kind==='EVALUATE'&&!decision&&!summary.escalationPrepared)btn(panel,'Évaluer le dossier',evaluate,true,'adaptive-evaluate');
 if(next.kind==='WAIT_INFORMATION')add(panel,'p','Vous pouvez compléter le dossier ultérieurement ou demander une évaluation.','muted');
 if(q.hypotheses.length){const box=details(panel,'Hypothèses documentaires et preuves');box.open=false;for(const x of q.hypotheses){const item=add(box,'div',undefined,'item');add(item,'strong',x.label+' · '+assessmentLabels[x.assessment]);add(item,'p','Source : '+x.source_ref.version_id+' / '+x.source_ref.section+' · '+x.evidence_ids.length+' preuve(s) visible(s)','muted');}add(box,'p','Conditions documentaires, pas causes physiques.','muted');}
 if(spec?.prior&&queue.some(x=>x.incident_id===spec.prior))btn(panel,'Consulter le dossier antérieur (simulation)',()=>openCase(spec.prior));
 const ebtn=$('evaluate');if(ebtn&&$('adaptive-evaluate')){ebtn.hidden=true;}if(ebtn&&['IDENTIFY_CONTEXT','REPORT_C1','REVIEW_REPORT','REVIEW_CONFLICT','WAIT_INFORMATION'].includes(next.kind)){ebtn.classList.remove('primary');ebtn.textContent='Évaluer malgré les informations manquantes';}
 const memory=details(panel,'Historique réel MTA — consultation informative');
 if(h.status==='NOT_LOADED'){add(memory,'p','Aucun CSV fourni au lanceur.','muted');return;}
 add(memory,'p',h.unique_rows+' événements · '+h.candidate_episode_count+' épisodes candidats · '+h.possible_recurrence_count+' équipements avec débuts multiples');
 add(memory,'p','Historique externe : aucun lien automatique avec l’équipement fictif. Un motif déclaré n’est pas une cause vérifiée.','muted');
 const eq=add(memory,'input');eq.id='history-equipment';eq.maxLength=128;eq.placeholder='Identifiant MTA exact (optionnel)';const lab1=el('label','Équipement MTA');lab1.htmlFor=eq.id;memory.insertBefore(lab1,eq);
 const rs=add(memory,'input');rs.id='history-reason';rs.maxLength=160;rs.placeholder='Mots du motif déclaré, en anglais';const lab2=el('label','Motif déclaré');lab2.htmlFor=rs.id;memory.insertBefore(lab2,rs);
 const results=add(memory,'div');
 const search=btn(memory,'Rechercher dans l’historique',async()=>{results.replaceChildren();if(!eq.value.trim()&&!rs.value.trim()){notify('Renseignez un identifiant ou un motif.',true);return;}const args=new URLSearchParams({revision:String(rev),equipment:eq.value,reason:rs.value});const r=await api(path+'/history?'+args);if(current!==id||summary?.revision!==rev)return;add(results,'p',r.matches+' épisode(s) candidat(s) · '+r.episodes.length+' affiché(s)');for(const x of r.episodes){const item=add(results,'div',undefined,'item');add(item,'strong',x.equipment+' · '+x.reported_start_text);add(item,'p',x.reported_reasons.join(' ; ')||'Motif non indiqué');add(item,'p',x.last_feed_status==='NO_LONGER_REPORTED'?'Non signalé dans la dernière observation':x.last_feed_status==='AMBIGUOUS_AT_LAST_TIMESTAMP'?'Dernier état ambigu':'Indisponibilité signalée lors de la dernière observation','muted');add(item,'p','Dernière observation UTC : '+x.last_observed_utc,'muted');add(item,'p','Réparation non vérifiée · '+x.row_ids.length+' événement(s)','muted');}const provenance=details(results,'Provenance de l’export local');add(provenance,'p',r.attribution);add(provenance,'p',r.input_sha256,'muted');},false,'history-search');memory.insertBefore(search,results);
};
// Make evidence region keyboard-focusable for review without auto-confirming.
$('evidence').tabIndex=-1;
function evidenceFocus(){ $('evidence').scrollIntoView({block:'center'});$('evidence').focus(); }
// Existing focus helper accepts the virtual review target.
const oldFocusField=focusField;focusField=function(id){if(id==='evidence-review-target')return evidenceFocus();return oldFocusField(id);};

function renderHandoff(parent,h){
 const d=details(parent,'Dossier pour le spécialiste (informatif)');d.classList.add('handoff');
 add(d,'p','Synthèse attribuée, non transmise. Aucun diagnostic causal ni autorisation.','muted');
 add(d,'h3','Profils soutenus par les comptes rendus');
 if(!h.supported_profiles.length)add(d,'p','Aucun profil établi sur les mentions disponibles.');
 for(const p of h.supported_profiles)add(d,'p',p.label+' · '+p.report_ids.length+' observation(s) attribuée(s)');
 if(h.conflicting_fields.length){add(d,'h3','Contradictions à clarifier');for(const f of h.conflicting_fields)add(d,'p',f.label);}
 add(d,'h3','Documents identifiés');
 const labels={PRESENT:'Signalé disponible',ABSENT_REPORTED:'Signalé absent',UNKNOWN:'Non établi',CONFLICT:'Contradictoire'};
 for(const doc of h.documents){add(d,'p',doc.label+' — '+labels[doc.status]);const src=details(d,'Référence publique · '+doc.label);add(src,'p',doc.source_record.publisher+' · '+doc.section);add(src,'p',doc.source_record.url);}
 const u=details(d,'Informations non établies ('+h.unknown_fields.length+')');for(const f of h.unknown_fields)add(u,'p',f.label+(f.answered?' · réponse inconnue':' · non renseigné'));
}
// G6b2d: revision-bound, transient technical worksheet; never G2 evidence.
const technicalInvalidate=invalidate,technicalBrief=labBrief;
let technicalDraft=null;
invalidate=function(){technicalInvalidate();technicalDraft=null;clear('technical-context');};
labBrief=async function(id){
 await technicalBrief(id);clear('technical-context');
 if(!summary||summary.access!=='OWNER'||!can('CHECK')||page!=='desk')return;
 const rev=summary.revision;const path='/maintenance/incidents/'+encodeURIComponent(id);
 const panel=details($('technical-context'),'Diagnostic technique · profils et mémoire');panel.id='technical-review';
 add(panel,'p','Pistes de diagnostic documentaire. Sélectionnez uniquement des informations déjà disponibles. Aucun geste physique, aucune preuve G2 ni autorisation. Les réponses non enregistrées sont temporaires. Une synthèse enregistrée demeure un compte rendu, jamais une preuve G2.','muted');
 const body=add(panel,'div');
 const memory=details(panel,'Synthèses techniques enregistrées');
 let stored=await api(path+'/technical-memory?revision='+rev);
 if(current!==id||summary?.revision!==rev)return;
 const isEsc=stored.binding?.publication_id==='INFO-KB-ESCALATOR-REPORT-v1';const family=isEsc?'ESCALATOR':'ELEVATOR';
 const start=btn(panel,isEsc?'Ouvrir l’analyse escalator':'Ouvrir l’analyse ascenseur',async()=>{technicalDraft={revision:rev,family,observations:[]};await updateTechnical();},true,'technical-start');
 function showMemory(){
   memory.replaceChildren(el('summary','Synthèses techniques enregistrées ('+stored.records.length+')'));
   if(!stored.binding){start.disabled=true;add(memory,'p','Connaissance publiée absente ou incompatible. Analyse suspendue.','kb-warning');}
   for(const item of stored.records.slice().reverse()){
      const d=details(memory,'#'+item.seq+' · '+(item.current?'Contexte courant':'Historique — à réexaminer'));
      add(d,'p',item.recorded_at+' · '+item.binding.actor_id+' · '+item.binding.publication_id);add(d,'p',item.reason);add(d,'p','Aucune autorisation ni preuve de résolution.','muted');
      if(item.assessment.handoff)renderHandoff(d,item.assessment.handoff);
      for(const obs of item.assessment.observations){add(d,'p',obs.question+' · '+obs.value+' · '+obs.reference);}
      if(item.current&&stored.binding)btn(d,'Reprendre cette synthèse',async()=>{technicalDraft={revision:rev,family,observations:JSON.parse(JSON.stringify(item.assessment.observations))};await updateTechnical();});
   }
 }
 showMemory();
 if(!['OPEN','QUALIFYING'].includes(summary.state))start.disabled=true;
 async function updateTechnical(){
   if(!technicalDraft||current!==id||summary?.revision!==rev)return;
   const r=await api(path+'/technical-review',technicalDraft);if(current!==id||summary?.revision!==rev||!technicalDraft)return;
   body.replaceChildren();start.hidden=true;const n=r.next;
   add(body,'h3',n.kind==='SAFETY_REVIEW'?'Situation de sécurité à clarifier':n.kind==='REVIEW_CONFLICT'?'Comptes rendus contradictoires':n.kind==='QUESTION'?'Question technique ciblée':'Synthèse des pistes techniques');
   add(body,'p',n.message,['SAFETY_REVIEW','REVIEW_CONFLICT'].includes(n.kind)?'kb-warning':'muted');if(n.kind==='SAFETY_REVIEW')add(body,'p','Aucune remise en service proposée. Enregistrez la synthèse pour conserver cette alerte dans le dossier ; une clôture documentaire ne la lève pas.','kb-warning');
   if(n.question&&n.kind==='QUESTION'){
      const v=field(body,n.question.label,'technical-value',[['','Choisir'],['PRESENT','Oui, mentionné'],['ABSENT_REPORTED','Non, explicitement indiqué absent'],['UNKNOWN','Non établi']]);
      const src=field(body,'Origine de l’information','technical-origin',[['','Choisir'],['OPERATOR_REPORT','Signalement opérateur'],['TECHNICIAN_REPORT','Compte rendu technicien'],['DOCUMENT_REPORT','Document disponible']]);
      const l=add(body,'label','Référence ou extrait du compte rendu');l.htmlFor='technical-reference';const ref=add(body,'textarea');ref.id='technical-reference';ref.rows=2;ref.maxLength=500;
      btn(body,'Consigner dans le brouillon',async()=>{if(!v.value||!src.value||!ref.value.trim()){notify('Renseignez la réponse, son origine et sa référence.',true);return;}technicalDraft.observations.push({id:key(),question:n.question.id,value:v.value,origin:src.value,reference:ref.value.trim()});await updateTechnical();},true,'technical-add');
   }
   const diff=r.differentiation;const profiles=details(body,'Profils de signalement ('+diff.patterns.length+')');profiles.open=false;
   const pLabels={SUPPORTED_BY_REPORT:'Soutenu',NOT_MATCHING_REPORT:'Ne correspond pas au compte rendu',UNDETERMINED:'À établir',CONFLICT:'Contradictoire'};
   add(profiles,'p','Profils non exclusifs ; aucune cause confirmée.','muted');if(n.kind==='TECHNICAL_REVIEW'||n.kind==='REVIEW_CONFLICT')profiles.open=true;const totals=add(profiles,'div',undefined,'profile-totals');for(const [k,label] of [['SUPPORTED_BY_REPORT','Soutenus'],['CONFLICT','Contradictoires'],['UNDETERMINED','À établir'],['NOT_MATCHING_REPORT','Non concordants']]){const n=add(totals,'span',diff.patterns.filter(x=>x.status===k).length+' '+label,'profile-count');n.dataset.state=k;}
   for(const p of diff.patterns){const d=details(profiles,p.label+' — '+pLabels[p.status]);add(d,'p',p.limit);add(d,'p','Source : '+p.source_record.publisher+' · '+p.section);add(d,'p',p.source_record.url,'muted');add(d,'p','Rapports concordants : '+p.supporting_ids.length+' · divergents : '+p.opposing_ids.length+' · informations manquantes : '+p.missing_questions.length);}
   if(diff.selection)add(body,'p','Question ciblée : '+diff.selection.affected_patterns+' profils concernés ; '+diff.selection.opposite_pattern_pairs+' paire(s) de critères opposés.','muted');
   const list=details(body,'Observations attribuées ('+r.observations.length+')');
   for(const row of r.observations){const item=add(list,'div',undefined,'item');add(item,'p',row.question+' · '+row.value+' · '+row.origin);add(item,'p',row.reference);btn(item,'Retirer du brouillon',async()=>{technicalDraft.observations=technicalDraft.observations.filter(x=>x.id!==row.id);await updateTechnical();});}
   const hypotheses=details(body,'Pistes et références techniques publiques');hypotheses.open=false;
   const labels={SUPPORTED_BY_REPORT:'Soutenue par un signalement',NOT_REPORTED_PRESENT:'Non observée selon le compte rendu',UNDETERMINED:'À établir',CONFLICT:'Contradiction'};
   for(const h of r.hypotheses){const item=add(hypotheses,'div',undefined,'item');add(item,'strong',h.label+' — '+labels[h.status]);add(item,'p',h.fact);add(item,'p',h.limit,'muted');const provenance=details(item,'Source technique publique');add(provenance,'p',h.source_record.publisher+' · '+h.section);add(provenance,'p',h.source_record.url);}
   if(r.handoff)renderHandoff(body,r.handoff);
   const saveArea=n.kind==='QUESTION'?details(body,'Enregistrer ou exporter une synthèse intermédiaire'):body;const why=add(saveArea,'textarea');why.placeholder='Motif de conservation de la synthèse';why.maxLength=500;why.setAttribute('aria-label','Motif de conservation de la synthèse');
   btn(saveArea,'Enregistrer la synthèse attribuée',async()=>{if(!why.value.trim()||!r.observations.length){notify('Observation et motif requis.',true);return;}await api(path+'/technical-memory',{...technicalDraft,binding:r.binding,expected_head:r.head,reason:why.value.trim()});stored=await api(path+'/technical-memory?revision='+rev);await loadSafetyNotice();showMemory();memory.open=true;notify('Synthèse technique enregistrée — sans autorité G2.');await updateTechnical();},true,'technical-save');
   btn(saveArea,'Exporter la synthèse technique (brouillon)',()=>{const blob=new Blob([JSON.stringify(r,null,2)],{type:'application/json'});const a=el('a');a.href=URL.createObjectURL(blob);a.download=id+'-technical-draft-R'+rev+'.json';a.click();URL.revokeObjectURL(a.href);});
   btn(body,'Réinitialiser le brouillon',async()=>{technicalDraft.observations=[];await updateTechnical();});
 }
 const m=details(panel,'Mentions techniques dans l’historique MTA');btn(m,'Analyser les motifs déclarés',async()=>{const r=await api(path+'/history-mentions?revision='+rev);if(current!==id||summary?.revision!==rev)return;result.replaceChildren();if(r.status==='NOT_LOADED'){add(result,'p','CSV non chargé.');return;}add(result,'p',r.episodes+' épisodes candidats. Catégories non exclusives, mentions littérales seulement.');for(const [k,v] of Object.entries(r.mention_counts)){add(result,'p',k+' : '+v+' épisode(s)');add(result,'p',(r.examples[k]||[]).join(' ; '),'muted');}add(result,'p','Sans mention reconnue : '+r.unclassified+' · Réparations vérifiées : 0','muted');},false,'technical-history');const result=add(m,'div');
};

// G8a: present existing signalement above action; keep all controls and handlers.
const brandContext=renderContext,brandOpen=openCase,brandLogout=logOut,brandRun=run;
renderContext=function(){brandContext();const box=$('incident-report');box.replaceChildren();const report=$('context').querySelector('.reporttext');if(report){const title=report.previousElementSibling;if(title?.tagName==='H3')box.append(title);box.append(report);}};
openCase=async function(...args){clear('incident-report');return brandOpen(...args);};
logOut=function(){brandLogout();clear('incident-report');};
run=async function(fn){try{return await brandRun(fn);}finally{if(!summary)clear('incident-report');}};

// G8a2 presentation: never alter the server evidence collection or decision.
const unifiedBrief=labBrief;
labBrief=async function(id){await unifiedBrief(id);const panel=$('lab-context').querySelector('.lab-brief');
 if(panel&&(panel.classList.contains('qualification-complete')||decision||summary?.escalationPrepared)){
   const fold=details($('lab-context'),'Qualification et historique (consultation)');fold.classList.add('completed-qualification');fold.append(panel);
 }
};
const unifiedEvidence=renderEvidence;
renderEvidence=function(e){unifiedEvidence(e);const p=$('evidence');const items=[...p.children].filter(n=>n.classList.contains('item'));const seen=new Map();
 // Only visually group matching outcome rows; retain every row, source, and technical status.
 for(const [i,row] of e.evidence.entries()){if(row.assertion_type!=='OUTCOME_EVIDENCE')continue;const n=items[i];if(!n)continue;
 const k=JSON.stringify([row.code,row.value,row.status,row.context_current,row.source_ref]);const old=seen.get(k);
 if(!old){seen.set(k,{node:n,fold:null,count:1});continue;}
 if(!old.fold){old.fold=details(old.node,'Autres observations identiques');old.fold.classList.add('repeated-evidence');}
 old.count++;old.fold.querySelector('summary').textContent='Autres observations de même valeur ('+(old.count-1)+')';old.fold.append(n);
 }
};
const unifiedGuide=renderGuide;
renderGuide=function(){unifiedGuide();if(summary?.state!=='PENDING_VERIFICATION'||!labEvidence||labEvidence.incident.revision!==summary.revision)return;
 const codes=guide?.criteria_codes||[];const rows=labEvidence.evidence.filter(r=>r.assertion_type==='OUTCOME_EVIDENCE'&&r.status==='ACTIVE'&&r.context_current);
 if(!codes.length||labEvidence.redacted_evidence_count||!codes.every(code=>rows.some(r=>r.code===code&&r.value===true)&&!rows.some(r=>r.code===code&&r.value!==true)))return;
 const p=$('decision'),start=[...p.children].find(n=>n.tagName==='H3'&&n.textContent==='Preuve de résultat requise'),end=$('outcome'),verify=$('verify');if(!start||!end||!verify)return;
 const group=[];for(let n=start;n;n=n.nextElementSibling){group.push(n);if(n===end)break;}
 const fold=details(p,'Ajouter une autre observation de résultat');p.insertBefore(fold,start);for(const n of group)fold.append(n);
 const hint=el('p','Preuve positive enregistrée. Le serveur doit encore vérifier la clôture.','muted');p.insertBefore(hint,verify);verify.classList.add('primary');
};

const modeLabel=document.querySelector('.mode-label');modeLabel.textContent=aiMode==='local'?'Local · IA configurée (exécution à vérifier)':aiMode==='fixture'?'Local · IA de test':'Local · Mode documentaire';

// G8b: a single active workspace; all mutations remain on the inherited handlers.
let focusTab='work',focusQueue=false;
const focusViews=['work','context','sources','history','ai'];
function focusChoose(tab){if(busy)return;focusTab=tab;focusSync();const h=$('focus-'+tab+'-view')?.querySelector('h2');if(h){h.tabIndex=-1;h.focus({preventScroll:true});} }
for(const name of focusViews)$('focus-'+name).addEventListener('click',()=>focusChoose(name));
$('focus-back').addEventListener('click',()=>{if(busy)return;focusQueue=true;focusSync();$('filter').focus();});
function localLink(parent,label,fn){const b=add(parent,'button',label,'focus-link');b.type='button';b.addEventListener('click',fn);return b;}
function focusHome(){ $('context-home').append($('context'));$('evidence-home').append($('evidence'));$('context').classList.remove('focus-context-inline');$('evidence').classList.remove('focus-review-inline'); }
// Group rows by the server's actual status, not merely by their displayed value.
const focusEvidence=renderEvidence;
renderEvidence=function(e){focusEvidence(e);const host=$('evidence');const rows=[...host.children].filter(n=>n.classList.contains('item'));if(!rows.length)return;
 const pending=el('section',undefined,'focus-pending');const present=el('section',undefined,'focus-confirmed');const historical=el('details',undefined,'technical focus-evidence-history');historical.append(el('summary','Observations antérieures, signalées ou extraites'));
 let pendingCount=0,presentCount=0,historyCount=0;
 for(const n of rows){const actionable=n.querySelector('button')&&n.dataset.evidenceKind==='REPORTED'&&n.dataset.evidenceCurrent==='true';if(actionable){pendingCount++;pending.append(n);}else if(n.dataset.evidenceCurrent==='true'&&['CONFIRMED','OUTCOME_EVIDENCE'].includes(n.dataset.evidenceKind)){presentCount++;present.append(n);}else{historyCount++;historical.append(n);}}
 const history=host.querySelector('details');const anchor=history||$('export');
 if(pendingCount){pending.prepend(el('h3','À examiner ('+pendingCount+')'));host.insertBefore(pending,anchor);}
 if(presentCount){present.prepend(el('h3','Preuves actuelles ('+presentCount+')'));host.insertBefore(present,anchor);}
 if(historyCount){historical.querySelector('summary').textContent+=' ('+historyCount+')';host.insertBefore(historical,anchor);}
};
// Preserve the manual observation form as an optional correction, never as a competing next action.
const focusContext=renderContext;
renderContext=function(){focusContext();const c=$('context');const h=[...c.children].find(n=>n.tagName==='H3'&&n.textContent==='Observation humaine');if(h){const fold=details(c,'Ajouter une observation manuelle');c.insertBefore(fold,h);for(let n=h;n&&n!==fold;){const next=n.nextElementSibling;fold.append(n);n=next;} }
 for(const id of ['asset','scope'])$(id)?.addEventListener('change',()=>{focusTab='work';focusSync();});
};
const focusInvalidate=invalidate;
invalidate=function(){focusHome();focusInvalidate();clear('focus-history-content');};
const focusOpen=openCase;
openCase=async function(...args){focusHome();focusQueue=false;focusTab='work';await focusOpen(...args);};
const focusLogout=logOut;
logOut=function(){focusHome();focusLogout();focusQueue=false;focusTab='work';clear('focus-history-content');clear('focus-links');$('focus-case-name').textContent='';focusSync();};
const focusOldField=focusField;
focusField=function(id){if(id==='asset'){focusTab='context';focusSync();}else if(id==='evidence-review-target'){focusTab='sources';focusSync();}return focusOldField(id);};
function focusMoveSupplement(){const p=$('lab-context').querySelector('.lab-brief');if(!p)return;
 const spec=labDesign.cases.find(x=>x.id===current);const first=p.querySelector(':scope > h3');if(spec&&first?.textContent===spec.title){const goal=first.nextElementSibling;const fold=details($('focus-history-content'),'Objectif de l’exercice');fold.append(first);if(goal?.tagName==='P')fold.append(goal);}

 for(const d of [...p.children].filter(n=>n.tagName==='DETAILS'))$('focus-history-content').append(d);
 for(const b of [...p.children].filter(n=>n.tagName==='BUTTON'&&n.textContent.includes('dossier antérieur')))$('focus-history-content').append(b);
}
function focusAiReview(){const box=$('ai-review-result');if(!box)return;const rows=[...box.querySelectorAll(':scope > .item')];const submit=$('ai-review-submit');if(!rows.length||!submit){$('ai-analyze')?.classList.add('primary');return;}if(box.querySelector('.focus-review-nav'))return;
 let index=0;const nav=add(box,'div',undefined,'focus-review-nav');const label=add(nav,'p','','muted');label.setAttribute('aria-live','polite');const controls=add(nav,'div',undefined,'focus-review-controls');const back=localLink(controls,'Précédente',()=>{index--;paint();});const next=localLink(controls,'Proposition suivante',()=>{const s=$('ai-choice-'+index),v=$('ai-value-'+index),r=$('ai-reason-'+index);if(!s.value||!r.value.trim()||(s.value==='CORRECT'&&!v.value)){notify('Choisissez une décision et indiquez son motif.',true);return;}index++;paint();});next.classList.add('primary');nav.append(submit);
 function paint(){rows.forEach((n,i)=>n.hidden=i!==index);label.textContent='Proposition '+(index+1)+' / '+rows.length+' · revue humaine obligatoire';back.hidden=index===0;next.hidden=index===rows.length-1;submit.hidden=index!==rows.length-1;rows[index].querySelector('select')?.focus({preventScroll:true});}paint();$('ai-analyze')?.classList.remove('primary');
}
function focusSync(){focusHome();const has=!!summary&&page==='desk'&&!focusQueue;const inDesk=page==='desk';$('focus-case').hidden=!has;$('focus-queue').hidden=has;$('focus-back').hidden=!has;$('focus-case-title').hidden=!has;$('progress').hidden=!has;if(!inDesk||!has)return;
 const aiAvailable=!$('ai-center').hidden&&!!$('ai-center').querySelector('.ai-review');$('focus-ai').hidden=!aiAvailable;if(focusTab==='ai'&&!aiAvailable)focusTab='work';
 for(const name of focusViews){$('focus-'+name+'-view').hidden=focusTab!==name;$('focus-'+name).setAttribute('aria-pressed',String(focusTab===name));}
 focusMoveSupplement();const lab=$('lab-context'),panel=lab.querySelector('.lab-brief'),kind=panel?.dataset.nextKind;const d=$('decision');const links=$('focus-links');links.replaceChildren();const inline=$('focus-inline');
 const a=$('asset'),s=$('scope');const dirty=!!a&&!!s&&(a.value!==(summary.asset_id==='UNKNOWN'?'':summary.asset_id)||s.value!==(summary.context?.scope==='UNKNOWN'?'':summary.context?.scope));
 if(dirty){$('focus-ai').hidden=true;if(focusTab==='ai'){focusTab='work';for(const name of focusViews){$('focus-'+name+'-view').hidden=focusTab!==name;$('focus-'+name).setAttribute('aria-pressed',String(focusTab===name));}}}
 const isOwner=summary.access==='OWNER';const adaptive=isOwner&&!decision&&!summary.escalationPrepared&&['OPEN','QUALIFYING'].includes(summary.state)&&panel&&kind!=='SERVER_WORKFLOW';
 lab.hidden=!adaptive||dirty;d.hidden=false;d.classList.remove('focus-fallback');
 if($('adaptive-context'))$('adaptive-context').hidden=false;if($('adaptive-review'))$('adaptive-review').hidden=false;
 let title='Décision et prochaine action';
 if(dirty){title='Confirmer le nouveau contexte';d.hidden=true;}
 else if(adaptive){title=summary.state==='OPEN'?'Commencer le dossier':'Qualification';d.classList.add('focus-fallback');if(kind==='BEGIN'||kind==='EVALUATE')d.hidden=true;}
 else if(summary.state==='RESOLVED_VERIFIED')title='Résultat documentaire vérifié';else if(summary.state==='ESCALATED')title='Escalade attestée — incident non résolu';else if(summary.state==='CLOSED_UNVERIFIED')title='Clôture sans preuve';else if(summary.state==='PENDING_VERIFICATION')title='Vérifier le résultat';else if(summary.state==='IN_PROGRESS')title='Étape de traitement';else if(summary.state==='PROCEDURE_APPLICABLE')title='Parcours applicable';
 $('focus-question').textContent=title;
 const terminal=['RESOLVED_VERIFIED','ESCALATED','CLOSED_UNVERIFIED'].includes(summary.state);$('focus-kicker').textContent=terminal?'RÉSULTAT DU DOSSIER':'PROCHAINE ACTION';
 const spec=labDesign.cases.find(x=>x.id===current);$('focus-case-name').textContent=spec?.title||(current==='LAB-AI-01'?'Qualification assistée — simulation':'');
 const revText=$('summary').querySelector(':scope > p');const tech=$('summary').querySelector('details');if(revText&&tech)tech.append(revText);
 // Show the exact published excerpt beside a check/step, not just a button label.
 d.querySelector('.focus-source-excerpt')?.remove();const trigger=$('check')||$('step');const excerpt=$('sources').querySelector('pre');
 if(trigger&&excerpt&&!dirty){const quote=el('div',undefined,'focus-source-excerpt');add(quote,'p','Extrait documentaire de référence','muted');add(quote,'pre',excerpt.textContent);trigger.parentElement.insertBefore(quote,trigger);}
 
 if(focusTab==='work'&&(dirty||(adaptive&&kind==='IDENTIFY_CONTEXT'))){inline.append($('context'));$('context').classList.add('focus-context-inline');if($('adaptive-context'))$('adaptive-context').hidden=true;}
 if(focusTab==='work'&&adaptive&&['REVIEW_REPORT','REVIEW_CONFLICT'].includes(kind)){
   if($('evidence').querySelector('.focus-pending')){inline.append($('evidence'));$('evidence').classList.add('focus-review-inline');if($('adaptive-review'))$('adaptive-review').hidden=true;}
 }
 if(focusTab==='work'){
   if(aiAvailable&&!dirty&&!decision&&summary.state==='QUALIFYING')localLink(links,'Analyser le signalement avec l’IA locale',()=>focusChoose('ai'));
   if($('sources').children.length)localLink(links,'Voir la source et la justification',()=>focusChoose('sources'));
   if(isOwner)localLink(links,'Lire le signalement initial',()=>{focusChoose('context');$('report-fold').open=true;});
 }
 if(focusTab==='ai'){const fold=$('ai-center').querySelector('details');if(fold)fold.open=true;focusAiReview();}
 // One server-specified option is a read-only label, not a redundant form choice.
 for(const id of ['checkcode','outcode']){const select=$(id);if(select&&select.options.length===1&&!select.dataset.focusCompact){select.dataset.focusCompact='true';const label=select.previousElementSibling;const text=el('p',label.textContent+' : '+select.options[0].textContent,'focus-single-option');label.hidden=true;select.hidden=true;select.parentElement.insertBefore(text,select);}}
 // Technical justification remains in the same card but after its main action.
 const detail=[...d.children].find(n=>n.tagName==='DETAILS'&&n.querySelector(':scope > summary')?.textContent==='Conditions et décision technique');if(detail)d.append(detail);
 // A new decision is visible before a recalculation control; leave recalculation available.
 const ev=$('evaluate');if(decision&&ev){ev.classList.remove('primary');ev.textContent='Réévaluer le dossier';d.append(ev);}
 // The existing guard, source and outcome details remain available; no action is inferred from layout.
}
const focusRun=run;
run=async function(fn){const active=document.activeElement;const oldCase=current,oldRev=summary?.revision;try{return await focusRun(fn);}finally{focusSync();if(page==='desk'&&summary&&focusTab==='work'&&!focusQueue&&(oldCase!==current||oldRev!==summary.revision)&&(!active?.isConnected||active.closest('#focus-case')||active.closest('#queue')||active.closest('#homecases'))){$('focus-question').focus({preventScroll:true});$('focus-question').scrollIntoView({block:'nearest'});}}};
// Never leave a stale card visible after a local expiry event.
const focusExpire=invalidate;invalidate=function(){focusExpire();if(!busy)focusSync();};
focusSync();

// G8c: optional revision-bound diagnostic inside the single assistance surface.
// Only the known elevator exercise gets an inline invitation; no equipment inference.
let integratedTechnical=false;
const g8cHome=focusHome;
focusHome=function(){g8cHome();const host=$('technical-context');const inline=$('focus-technical-inline');const panel=inline.querySelector('#technical-review');if(panel)host.append(panel);inline.hidden=true;};
const g8cInvalidate=invalidate;
invalidate=function(){integratedTechnical=false;g8cInvalidate();};
const g8cChoose=focusChoose;
focusChoose=function(tab){if(busy)return;integratedTechnical=false;g8cChoose(tab);};
const g8cSync=focusSync;
focusSync=function(){g8cSync();if(page!=='desk'||!summary||focusQueue||focusTab!=='work')return;
 const panel=$('technical-review'),start=$('technical-start'),a=$('asset'),s=$('scope');
 const eligible=!!panel&&!!start&&!start.disabled&&((current==='LAB-01'&&summary.asset_id==='DEMO-A'&&summary.context?.scope==='A')||(current==='LAB-ESC-01'&&summary.asset_id==='DEMO-B'&&summary.context?.scope==='B'))&&summary.access==='OWNER'&&summary.state==='QUALIFYING'&&!decision&&!summary.escalationPrepared&&can('CHECK')&&(!a||a.value===summary.asset_id)&&(!s||s.value===summary.context.scope);
 if(!eligible){integratedTechnical=false;return;}
 const links=$('focus-links'),inline=$('focus-technical-inline');
 if(!integratedTechnical){localLink(links,current==='LAB-ESC-01'?'Examiner les symptômes de l’escalator (facultatif)':'Examiner les symptômes de l’ascenseur (facultatif)',()=>{if(busy)return;integratedTechnical=true;focusSync();$('focus-question').focus();});return;}
 $('lab-context').hidden=true;$('decision').hidden=true;$('focus-inline').hidden=true;links.replaceChildren();
 $('focus-question').textContent=current==='LAB-ESC-01'?'Diagnostic technique — escalator':'Diagnostic technique — ascenseur';$('focus-kicker').textContent='ANALYSE DOCUMENTAIRE FACULTATIVE';
 inline.hidden=false;inline.replaceChildren();localLink(inline,'← Revenir à la qualification et à la décision',()=>{if(busy)return;integratedTechnical=false;focusSync();$('focus-question').focus();});
 inline.append(panel);panel.open=true;panel.querySelector(':scope > summary').textContent='Observations, pistes et synthèses';
};
// Restore the inline context host when the optional analysis ends, including errors and logout.
const g8cRestoreHome=focusHome;focusHome=function(){g8cRestoreHome();$('focus-inline').hidden=false;};
// Compact equal visible rows without suppressing any independent action or opposite value.
const g8cEvidence=renderEvidence;
renderEvidence=function(e){g8cEvidence(e);for(const section of $('evidence').querySelectorAll('.focus-pending,.focus-confirmed')){
 const groups=new Map();for(const row of [...section.children].filter(x=>x.classList.contains('item'))){const k=row.dataset.evidenceGroup;if(!k)continue;const g=groups.get(k)||[];g.push(row);groups.set(k,g);}
 for(const group of groups.values()){if(group.length<2)continue;const fold=details(group[0],'Autres enregistrements de même valeur ('+(group.length-1)+')');for(const row of group.slice(1))fold.append(row);}
 }};
focusSync();

// G8d: keep the attributed safety notice separate from G2 and visible across tabs.
let savedSafety=null;
function paintSafetyNotice(){
 const box=$('safety-notice');box.replaceChildren();box.hidden=true;
 if(page!=='desk'||focusQueue||!summary||summary.access!=='OWNER'||!savedSafety||savedSafety.incident_id!==current||savedSafety.revision!==summary.revision)return;
 if(savedSafety.status!=='REVIEW_REQUIRED')return;
 box.hidden=false;add(box,'strong','Alerte technique enregistrée — à réexaminer');
 add(box,'p','Une synthèse signale une situation de sécurité à clarifier. Le résultat documentaire ne lève pas cette alerte. Aucune remise en service attestée.');
 const d=details(box,'Alertes enregistrées ('+savedSafety.alerts.length+')');
 for(const a of savedSafety.alerts){add(d,'p','Synthèse #'+a.seq+' · '+a.asset_id+' · R'+a.recorded_revision+' · '+(a.current?'Contexte courant':'Historique à réexaminer'));add(d,'p',a.message);}
}
async function loadSafetyNotice(){
 savedSafety=null;paintSafetyNotice();
 if(!summary||summary.access!=='OWNER'||!can('CHECK'))return;
 const id=current,rev=summary.revision;const x=await api('/maintenance/incidents/'+encodeURIComponent(id)+'/safety-notice?revision='+rev);
 if(current===id&&summary?.revision===rev){savedSafety=x;paintSafetyNotice();}
}
const g8dOpen=openCase;openCase=async function(...args){savedSafety=null;paintSafetyNotice();await g8dOpen(...args);await loadSafetyNotice();};
const g8dInvalidate=invalidate;invalidate=function(){g8dInvalidate();paintSafetyNotice();};
const g8dEvaluate=evaluate;evaluate=async function(){await g8dEvaluate();await loadSafetyNotice();};
const g8dSync=focusSync;focusSync=function(){g8dSync();paintSafetyNotice();};
const g8dLogout=logOut;logOut=function(){savedSafety=null;g8dLogout();paintSafetyNotice();};
focusSync();

function renderEscalationPacket(host,d){
 const p=add(host,'div',undefined,'item');p.id='escalation-packet';
 add(p,'h3','Dossier de reprise spécialiste');add(p,'p',d.asset_id+' · Périmètre '+d.context.scope+' · Révision '+d.revision);
 add(p,'p','Signalement initial (non vérifié) : '+d.original_report.text);
 add(p,'h4','Motif de l’escalade');add(p,'p',d.reason_codes.join(' · '));
 add(p,'h4','Observations documentaires confirmées');
 for(const e of d.confirmed_documentary_evidence)add(p,'p',(names[e.code]||e.code)+' : '+(e.value===true?'Vrai':e.value===false?'Faux':'Inconnu')+' · '+e.source_ref.version_id+' / '+e.source_ref.section);
 if(!d.confirmed_documentary_evidence.length)add(p,'p','Aucune preuve documentaire courante confirmée.');
 add(p,'h4','Vérifications documentaires effectuées');for(const c of d.documentary_checks)add(p,'p',c.check_id+' · '+c.evidence_id);if(!d.documentary_checks.length)add(p,'p','Aucune vérification admissible enregistrée dans ce dossier.');
 const t=d.technical_report.assessment;add(p,'h4','Analyse technique attribuée — non probante');
 if(t){add(p,'p','Synthèse enregistrée à la révision '+t.recorded_revision+' · '+t.recorded_at);for(const o of t.observations)add(p,'p',o.question+' · '+o.value+' · '+o.origin+' · '+o.reference);for(const x of t.handoff.supported_profiles)add(p,'p','Profil rapporté : '+x.label+' · '+x.source_record.publisher+' / '+x.section);for(const x of t.handoff.conflicting_fields)add(p,'p','Contradiction : '+x.label);for(const x of t.handoff.unknown_fields)add(p,'p','Non établi : '+x.label);for(const x of t.handoff.documents)add(p,'p',x.label+' · '+x.status+' · '+x.source_record.publisher+' / '+x.section);add(p,'p',t.next.message);}
 else add(p,'p','Aucune synthèse enregistrée compatible avec la préparation actuelle.');
 add(p,'p',d.technical_report.historical_visible_count+' synthèse(s) historique(s), non réutilisées comme constat courant.');
 if(d.safety_notices.length)add(p,'p','Attention : '+d.safety_notices.length+' alerte(s) de sécurité enregistrée(s), éventuellement historiques. Aucune levée d’alerte.','status warn');
 add(p,'p','Historique public : aucun rapprochement automatique. Cause, sécurité physique et livraison non vérifiées. Aucune autorisation opérationnelle.');
}
async function exportEscalation(pr){
 const data=await api(ws('escalation-export'),{expected_revision:summary.revision,target_role:pr.dossier.target_role,dossier_digest:pr.dossier_digest});
 const blob=new Blob([JSON.stringify(data,null,2)],{type:'application/json'});const a=el('a');a.href=URL.createObjectURL(blob);a.download=current+'-escalation-R'+summary.revision+'.json';a.click();URL.revokeObjectURL(a.href);notify('Export local audité · aucune transmission réelle.');
}

// G9a: documentary completion, visible alert and physical availability are independent.
function statusCard(host,label,value,kind){const c=add(host,'div',undefined,'case-status');c.dataset.kind=kind;add(c,'span',label,'muted');add(c,'strong',value);}
function safetyLabel(status){return status==='REVIEW_REQUIRED'?'Alerte à réexaminer':status==='NO_VISIBLE_SAVED_ALERT'?'Aucune alerte enregistrée visible — sécurité non établie':'Sécurité non établie — données non consultées';}
function paintCaseStatus(){const p=$('case-status-9a');p.replaceChildren();p.hidden=true;if(page!=='desk'||focusQueue||!summary)return;p.hidden=false;const status=savedSafety?.incident_id===current&&savedSafety?.revision===summary.revision?savedSafety.status:null;statusCard(p,'Investigation documentaire',states[summary.state]||summary.state,'document');statusCard(p,'Situation de sécurité',safetyLabel(status),status==='REVIEW_REQUIRED'?'alert':'unknown');statusCard(p,'État opérationnel','Remise en service non attestée','unknown');}
const g9paint=paintSafetyNotice;paintSafetyNotice=function(){g9paint();paintCaseStatus();};
const g9list=list;list=async function(){await g9list();if(page!=='home')return;const snapshot=await api('/workspace/demo-status');if(page!=='home')return;const rows=new Map(snapshot.incidents.map(x=>[x.incident_id,x]));let alerts=0,unavailable=0;for(const c of $('homecases').children){const id=c.querySelector('strong')?.textContent;if(!id)continue;const x=queue.find(q=>q.incident_id===id),r=rows.get(id);const st=r?.revision===x?.revision?r.safety_status:null;if(st==='REVIEW_REQUIRED')alerts++;if(!st||st==='NOT_VISIBLE_OR_STALE')unavailable++;const box=add(c,'div',undefined,'home-status');statusCard(box,'Sécurité',safetyLabel(st),st==='REVIEW_REQUIRED'?'alert':'unknown');statusCard(box,'État opérationnel','Non attesté','unknown');}const metric=add($('metrics'),'div',undefined,'panel metric');add(metric,'p','Alertes visibles à réexaminer','muted');add(metric,'strong',alerts);add(metric,'small',unavailable+' dossier(s) sans statut consultable · pas de mesure de sécurité physique');};
paintCaseStatus();

const g9bLogout=logOut;logOut=function(){g9bLogout();$('demo-reset').hidden=true;};

// Public entrypoints create a fresh isolated environment, never a shared demo account.
const openMode=document.body.dataset.access==='open';
$('open-demo').hidden=!openMode;$('invite-demo').hidden=openMode;
const entryButtons=Array.from(document.querySelectorAll('[data-entry]'));
for(const b of entryButtons)b.addEventListener('click',()=>{if(busy)return;for(const v of entryButtons)v.disabled=true;$('entry-status').textContent='Préparation de votre espace individuel…';run(async()=>{try{const r=await api('/demo/open',{entry:b.dataset.entry});await startDemoSession(r.entry_case);}finally{for(const v of entryButtons)v.disabled=false;$('entry-status').textContent='';}});});
// Restore only the session authenticated by the HttpOnly cookie. No client token storage.
run(async()=>{const r=await api('/demo/status');if(r.authenticated)await startDemoSession();});
