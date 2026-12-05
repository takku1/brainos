"""Pure operator projection over existing owners, never a cognitive controller."""
from copy import deepcopy


def current_pools(engine, training_audit):
    discovery=getattr(engine,'discovery',None)
    roles={'training':engine.budget_id,'measurement':engine.forest.measure_bid,
           'runtime':engine.runtime.budget_id,
           'discovery':discovery.get('budget_id') if isinstance(discovery,dict) else None}
    pools={}
    for role,bid in roles.items():
        if not bid: continue
        if bid in pools:
            pools[bid]['roles'].append(role)
            continue
        try:
            record=engine.store.get('budget',bid)
        except Exception:
            pools[bid]=dict(id=bid,roles=[role],status='unavailable',capacity={},available={},spent={},held={})
            continue
        held=({unit:detail.get('held') for unit,detail in training_audit.get('detail',{}).items()}
              if bid==engine.budget_id else {})
        pools[bid]=dict(id=bid,roles=[role],status='retired' if record.get('retired') else 'open',
            principal=record.get('principal'),parent=record.get('parent'),
            capacity=deepcopy(record.get('capacity',{})),available=deepcopy(record.get('available',{})),
            spent=deepcopy(record.get('spent',{})),held=held,
            balanced=training_audit.get('balanced') if bid==engine.budget_id else None)
    return list(pools.values())


def project(snapshot, *, activities=None, pools=()):
    """Copy observed facts; missing provenance stays missing, not inferred."""
    runtime=snapshot.get('runtime') or {}
    resources=snapshot.get('resources') or {}
    framework=snapshot.get('framework') or {}
    research=framework.get('research') or {}
    recent=(framework.get('activities') or {}).get('recent') or []
    cells=runtime.get('cells') or {}
    ids=set(cells)
    if not ids:
        ids={n['id'] for n in snapshot.get('nets',[]) if n.get('id')}
    medium=runtime.get('medium') or {}
    retained=(set(medium.get('gains') or {}) | set(medium.get('pressures') or {}) |
              {key[5:] for key in (medium.get('topics') or {}) if key.startswith('cell:')})-ids
    states=(runtime.get('lifecycle') or {}).get('states') or {}
    activity_state=activities or {}
    jobs=activity_state.get('job') or []
    job_states={}
    for job in jobs:
        status=job.get('status','unknown')
        job_states[status]=job_states.get(status,0)+1
    config=snapshot.get('config') or {}
    mission=next((n.get('operational',{}).get('purpose') for n in snapshot.get('nets',[])
                  if n.get('operational',{}).get('purpose')),None)
    if mission is None:
        mission=(snapshot.get('intent') or {}).get('objective')
    findings=[]
    def note(code,severity,title,detail):
        findings.append(dict(code=code,severity=severity,title=title,detail=detail))
    if retained:
        note('retained-medium-identities','info','Retained Medium entries',
             f'{len(retained)} cached identities are outside the current scheduled population; they are not displayed as active cells.')
    scheduled=runtime.get('scheduler_cells',len(ids))
    if states.get('active',0)>scheduled:
        note('lifecycle-record-scope','info','Stored state is not the current population',
             f"{states['active']} stored records are marked active; {scheduled} cells are scheduled here.")
    learning={n.get('id') for n in snapshot.get('nets',[]) if n.get('status')=='learning'}
    if learning-set(snapshot.get('trained') or []):
        note('poll-cycle-deltas','warning','Poll omitted committed cycle facts',
             'Learning status exists without matching trained IDs. This older snapshot may also zero its per-cycle burn and delivery deltas.')
    if not activities:
        note('activity-owner-unreported','info','Activity owner state unavailable',
             'Recent analysis receipts are visible, but they are not a count of currently executing intentions or jobs.')
    fixture=config.get('cyber_mode')=='fixture'
    if fixture:
        note('fixture-contexts','info','Scripted simulation profile',
             'Named scenario contexts come from the fixture schedule; they are not evidence of discovered security domains.')
    if snapshot.get('fault'):
        note('engine-fault','error','Engine fault',str(snapshot['fault'].get('message','Unknown fault')))
    if (resources.get('audit') or {}).get('balanced') is False:
        note('training-ledger','error','Training ledger is imbalanced',
             'Inspect the authoritative current-pool audit before further execution.')
    return dict(schema=1,cycle=snapshot.get('cycle'),frame=deepcopy(snapshot.get('frame')),
        profile=dict(environment=snapshot.get('env'),mode=config.get('cyber_mode'),
            development=snapshot.get('development_mode'),training_workers=config.get('training_workers'),
            kind='simulation',fixture=fixture),
        mission=dict(description=mission,provenance='configured description; versioned authorization not resolved here',
                     purpose_reference=None),
        population=dict(scheduled=scheduled,forest=len(snapshot.get('nets') or []),
            stored_states=deepcopy(states),retained_medium_ids=sorted(retained),
            current_medium=dict(topics={k:deepcopy(v) for k,v in (medium.get('topics') or {}).items()
                if not k.startswith('cell:') or k[5:] in ids},
                gains={k:v for k,v in (medium.get('gains') or {}).items() if k in ids},
                pressures={k:v for k,v in (medium.get('pressures') or {}).items() if k in ids})),
        work=dict(owner_reported=activities is not None,intentions=deepcopy(activity_state.get('intention') or []),
            activities=deepcopy(activity_state.get('activity') or []),jobs=deepcopy(jobs),
            job_states=job_states,recent_receipts=deepcopy(recent),
            execution_profile=deepcopy(activity_state.get('execution_profile') or []),
            basis='Activities records; recent validation-analysis receipts are historical outcomes'),
        resources=dict(pools=deepcopy(list(pools)),metered_cycle=deepcopy(resources.get('burn') or {}),
            current_training_audit=deepcopy(resources.get('audit') or {}),
            legacy_store_totals=dict(charged=resources.get('lifetime_charged_train'),
                capacity=resources.get('lifetime_capacity_issued'),
                scope='legacy aggregate across stored budget records; not current-pool capacity or comparable work')),
        evidence=dict(kind='validation-observations',mode=research.get('mode'),
            completed=research.get('completed'),queued=research.get('queued'),
            verification=research.get('verification'),independent_knowledge_verification=False,
            external_research='not reported by this profile',semantic_assistance='not reported by this profile',
            recent=deepcopy(research.get('recent') or [])),
        capabilities=deepcopy(snapshot.get('capabilities') or []),
        pressures=deepcopy((snapshot.get('health') or {}).get('signals') or {}),
        findings=findings,limits=deepcopy(snapshot.get('not_implemented') or []))
