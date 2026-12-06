"""Activities-owned goal records. No dispatch, evaluator or independent state.

Trusted local policies supply evidence and independently checked resolution
results. These records confer no authority and never execute supplied data.
"""
from copy import deepcopy

from ..kernel.contracts import Refused, digest


STATES = frozenset({'candidate', 'active', 'suspended', 'resolved', 'invalidated', 'superseded'})
RELATIONS = frozenset({'supports', 'requires', 'conflicts', 'refines', 'enables',
                       'substitutes', 'invalidates'})
TRANSITIONS = {
    'candidate': {'active', 'invalidated', 'superseded'},
    'active': {'suspended', 'resolved', 'invalidated', 'superseded'},
    'suspended': {'active', 'invalidated', 'superseded'},
    'resolved': {'active', 'invalidated', 'superseded'},
    'invalidated': {'candidate', 'superseded'},
    'superseded': set(),
}


def _text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 4096:
        raise Refused('bounded nonempty objective text required')
    return value


class ObjectiveRecords:
    """Persistence helpers mixed into Activities; all writes use its scope guard."""
    MAX_OBJECTIVES = 256
    MAX_RELATIONS = 1024
    MAX_REVISIONS = 128

    def _objective_evidence(self, references):
        if not isinstance(references, (list, tuple)) or not 1 <= len(references) <= 64:
            raise Refused('bounded objective evidence required')
        for ref in references:
            if not isinstance(ref, dict) or set(ref) != {'kind', 'id'}:
                raise Refused('typed evidence reference required')
            record = self.store.get(_text(ref['kind']), _text(ref['id']))
            if record.get('principal', self.runtime.principal) != self.runtime.principal:
                raise Refused('objective evidence principal mismatch')
        return deepcopy(list(references))

    def _objective_purpose(self, goal):
        self.runtime.purposes.readonly().resolve(goal['purpose'], goal['purpose_version'])

    def objective(self, key, *, purpose, purpose_version, desired, criteria,
                  originator, evidence, participants=(), category='functional'):
        with self.store.transaction():
            self._profile_guard()
            if len(self._records('objective')) >= self.MAX_OBJECTIVES:
                raise Refused('objective capacity reached')
            participants = sorted(set(participants))
            if len(participants) > 128 or any(p not in self.runtime.scheduler.cells for p in participants):
                raise Refused('available objective participants required')
            fields = dict(purpose=purpose, purpose_version=purpose_version,
                desired=_text(desired), criteria=_text(criteria), originator=_text(originator),
                evidence=self._objective_evidence(evidence), participants=participants,
                category=_text(category), revision=1, state='candidate', reason='generated',
                outcome=None, priority_reason='unranked', expected_gain=None)
            self._objective_purpose(fields)
            result = self._create('objective', key, **fields)
            self._create('objective-revision', digest([key, 1]), objective=key, record=result)
            return result

    def objective_revision(self, key, expected_revision, *, reason, evidence,
                           state=None, desired=None, criteria=None, participants=None,
                           outcome=None, priority_reason=None):
        with self.store.transaction():
            self._profile_guard()
            goal = self._get('objective', key)
            if type(expected_revision) is not int or goal['revision'] != expected_revision:
                raise Refused('stale objective revision')
            if goal['revision'] >= self.MAX_REVISIONS:
                raise Refused('objective revision capacity reached')
            target = state or goal['state']
            if target not in STATES or (target != goal['state'] and target not in TRANSITIONS[goal['state']]):
                raise Refused('invalid objective transition')
            if goal['state'] == 'superseded':
                raise Refused('superseded objective is immutable')
            if target in {'active', 'resolved'}:
                self._objective_purpose(goal)
            refs = self._objective_evidence(evidence)
            if target == 'resolved':
                self._objective_prerequisites(goal)
                if (not isinstance(outcome, dict) or set(outcome) != {'criterion', 'satisfied', 'evaluator'}
                        or outcome['criterion'] != goal['criteria'] or outcome['satisfied'] is not True
                        or not isinstance(outcome['evaluator'], str) or not outcome['evaluator']):
                    raise Refused('matching independently checked objective criterion required')
            elif outcome is not None:
                raise Refused('outcome requires objective resolution')
            if desired is not None:
                goal['desired'] = _text(desired)
            if criteria is not None:
                if target == 'resolved':
                    raise Refused('cannot change criterion while resolving')
                goal['criteria'] = _text(criteria)
            if participants is not None:
                participants = sorted(set(participants))
                if len(participants) > 128 or any(p not in self.runtime.scheduler.cells for p in participants):
                    raise Refused('available objective participants required')
                goal['participants'] = participants
            if priority_reason is not None:
                goal['priority_reason'] = _text(priority_reason)
            goal.update(revision=goal['revision'] + 1, state=target, reason=_text(reason),
                        evidence=refs, outcome=deepcopy(outcome))
            self._put('objective', goal)
            self._create('objective-revision', digest([key, goal['revision']]), objective=key, record=goal)
            self.store.event('objective-revised', objective=key, revision=goal['revision'], reason=reason)
            self._refresh()
            return deepcopy(goal)

    def objective_relation(self, source, relation, target, *, evidence, reason):
        with self.store.transaction():
            self._profile_guard()
            if relation not in RELATIONS or source == target:
                raise Refused('typed nonself objective relation required')
            if relation in {'conflicts', 'substitutes'}:
                source, target = sorted([source, target])
            a, b = self._get('objective', source), self._get('objective', target)
            if (a['purpose'], a['purpose_version']) != (b['purpose'], b['purpose_version']):
                raise Refused('objective relation purpose mismatch')
            self._objective_purpose(a)
            refs = self._objective_evidence(evidence)
            key = digest([source, a['revision'], relation, target, b['revision']])
            existing = self._records('objective-relation')
            if any(r['id'] == key for r in existing):
                return self._get('objective-relation', key)
            if len(existing) >= self.MAX_RELATIONS:
                raise Refused('objective relation capacity reached')
            if relation == 'requires':
                adjacency = {}
                for r in existing:
                    # Revision makes an edge stale, not withdrawn. Otherwise
                    # updating either endpoint could hide a dependency cycle.
                    if r['relation'] == 'requires':
                        adjacency.setdefault(r['source'], []).append(r['target'])
                pending, seen = [target], set()
                while pending:
                    node = pending.pop()
                    if node == source:
                        raise Refused('cyclic objective prerequisite')
                    if node not in seen:
                        seen.add(node)
                        pending.extend(adjacency.get(node, []))
            return self._create('objective-relation', key, source=source,
                source_revision=a['revision'], target=target, target_revision=b['revision'],
                relation=relation, evidence=refs, reason=_text(reason))

    def _relation_current(self, relation):
        return all(self._get('objective', relation[end])['revision'] == relation[end + '_revision']
                   for end in ('source', 'target'))

    def objective_ready(self, key, revision):
        goal = self._get('objective', key)
        self._objective_purpose(goal)
        if goal['revision'] != revision or goal['state'] != 'active':
            raise Refused('objective is stale or inactive')
        self._objective_prerequisites(goal)
        return goal

    def _objective_prerequisites(self, goal):
        key, revision = goal['id'], goal['revision']
        requirements = {}
        for r in self._records('objective-relation'):
            if r['source'] == key and r['relation'] == 'requires':
                # Historical dependencies remain obligations until explicitly
                # revalidated at both current endpoint revisions. A parent
                # priority/wording change must not silently unblock pursuit.
                requirements.setdefault(r['target'], []).append(
                    (r['source_revision'], r['target_revision']))
        for target, versions in requirements.items():
            dependency = self._get('objective', target)
            self._objective_purpose(dependency)
            if ((revision, dependency['revision']) not in versions
                    or dependency['state'] != 'resolved'):
                raise Refused('objective prerequisite unresolved or stale')

    def decompose_objective(self, parent, expected_revision, children, *, evidence, reason):
        """Atomic refinement; child specs use objective()'s named fields."""
        if not isinstance(children, list) or not 1 <= len(children) <= 16:
            raise Refused('bounded objective decomposition required')
        with self.store.transaction():
            goal = self._get('objective', parent)
            if goal['revision'] != expected_revision or goal['state'] not in {'candidate', 'active'}:
                raise Refused('stale or inactive decomposition parent')
            results = []
            for child in children:
                spec = deepcopy(child)
                key = spec.pop('key')
                result = self.objective(key, purpose=goal['purpose'],
                    purpose_version=goal['purpose_version'], evidence=evidence, **spec)
                self.objective_relation(result['id'], 'refines', parent,
                    evidence=evidence, reason=reason)
                results.append(result)
            return results

    def merge_objectives(self, key, sources, *, desired, criteria, originator, evidence, reason):
        """Preserve predecessors and their history; commitments need readoption."""
        if not isinstance(sources, dict) or not 2 <= len(sources) <= 16 or key in sources:
            raise Refused('bounded distinct merge predecessors required')
        with self.store.transaction():
            goals = [self._get('objective', source) for source in sources]
            if any(g['revision'] != sources[g['id']] or g['state'] == 'superseded' for g in goals):
                raise Refused('stale merge predecessor')
            if len({(g['purpose'], g['purpose_version']) for g in goals}) != 1:
                raise Refused('merge purpose mismatch')
            successor = self.objective(key, purpose=goals[0]['purpose'],
                purpose_version=goals[0]['purpose_version'], desired=desired, criteria=criteria,
                originator=originator, evidence=evidence,
                participants=sorted({p for g in goals for p in g['participants']}))
            for goal in goals:
                self.objective_revision(goal['id'], goal['revision'], state='superseded',
                    evidence=evidence, reason=reason)
                self.objective_relation(key, 'substitutes', goal['id'], evidence=evidence, reason=reason)
            return successor

    def _intention_objective_guard(self, intention):
        record = self._get('intention', intention)
        if record.get('objective'):
            self.objective_ready(record['objective'], record['objective_revision'])

    def objective_graph(self):
        with self.store.mutex:
            nodes = sorted(self._records('objective'), key=lambda r: r['id'])
            edges = self._records('objective-relation')
            for r in edges:
                r['current'] = self._relation_current(r)
            return dict(nodes=nodes, relations=edges,
                        revisions=self._records('objective-revision'))
