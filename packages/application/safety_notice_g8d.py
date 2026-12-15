"""Read-only projection of the caller-visible attributed technical reports.
No authority, no clearing mechanism, no G2 evidence, no physical safety conclusion.
"""
def safety_notice(view):
    alerts=[]
    for record in view['records']:
        assessment=record['assessment']
        if assessment['next']['kind']!='SAFETY_REVIEW':continue
        binding=record['binding']
        alerts.append({'seq':record['seq'],'digest':record['digest'],'recorded_at':record['recorded_at'],
                       'recorded_revision':binding['incident_revision'],'asset_id':binding['asset_id'],
                       'current':record['current'],'message':assessment['next']['message']})
    return {'incident_id':view['incident_id'],'revision':view['revision'],
            'scope':'CALLER_VISIBLE_SAVED_REPORTS_ONLY','status':'REVIEW_REQUIRED' if alerts else 'NO_VISIBLE_SAVED_ALERT',
            'alerts':alerts,'physical_safety_verified':False,'operational_authorization':False,
            'clearance_supported':False,'not_authorization':True}
