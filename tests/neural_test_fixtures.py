# Realistic provider stub: all canonical stages are present; tests may mutate them.
STAGES = ('intake','fact_network','liability','strategy','final_output')
DOMAINS = ('PERSONAL_CRIMINAL','UNIT_CIVIL','ORGANIZATIONAL')

def make_paths(prefix='p', event_id='CASE_REVIEW_PENDING_EVENTS'):
    paths = [{'path_id': f'{prefix}{d}', 'domain':d, 'event_id':event_id,
              'trace':{s:{'state':'PENDING'} for s in STAGES}} for d in DOMAINS]
    pipeline = {s:{row['path_id']:'PENDING' for row in paths} for s in STAGES}
    return paths,pipeline
