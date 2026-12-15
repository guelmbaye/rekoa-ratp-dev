"""Seed only disposable demo data; never import into a production database."""
BODY={'document_id':'INFO-REPERE-PCM','version_number':1,'title':'Registre documentaire PCM — simulation','allowed_roles':['R-A'],'text':'[S1]\nDans cet exercice fictif, la fiche de suivi documentaire est classée sous la référence FORM-SUIVI-A. Le registre ne prouve pas que la fiche est effectivement disponible.\n\n[S2]\nSi la fiche est absente ou si son rattachement est incertain, consigner ce constat. Ce document informatif ne définit aucune vérification opérationnelle ni autorisation.','synthetic_only':True}
def seed_information(info,tokens):
    s=info.create(tokens['AUTHOR-A'],BODY);vid=s['version_id']
    for rev,(action,role) in enumerate((('submit','AUTHOR-A'),('approve','APPROVER-A'),('publish','PUBLISHER-A'))):
        s=info.action(tokens[role],vid,action,{'expected_revision':rev,'reason':'Publication de formation fictive — simulation locale'})
    return s
