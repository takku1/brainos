"""Optional explicit observation timing/configuration, without inferred freshness.

New times are UTC epoch milliseconds. Legacy observed_at keeps its existing
clock domain. Metadata is a claim, never an attestation or independent witness.
"""
from copy import deepcopy
from .contracts import Refused, encode


FIELDS = ('event_time', 'collected_at', 'config', 'event_id', 'time_unit')


def observation_metadata(*, event_time=None, collected_at=None, config=None, event_id=None):
    for value in (event_time, collected_at):
        if value is not None and (type(value) is not int or not 0 <= value <= 9007199254740991):
            raise Refused('explicit UTC epoch millisecond integer required')
    if event_time is not None and collected_at is not None and event_time > collected_at:
        raise Refused('event cannot occur after collection')
    if config is not None and (not isinstance(config, dict) or set(config) != {'id', 'version'}
            or any(not isinstance(v, str) or not v or len(v) > 256 for v in config.values())):
        raise Refused('explicit observation configuration id/version required')
    if event_id is not None and (not isinstance(event_id, str) or not event_id or len(event_id) > 256):
        raise Refused('bounded event identity required')
    return dict(event_time=event_time, collected_at=collected_at, config=deepcopy(config),
                event_id=event_id, time_unit='utc-epoch-ms' if event_time is not None or collected_at is not None else None)


def normalize_observation(record):
    result = deepcopy(record)
    for field in FIELDS:
        result.setdefault(field, None)
    return result


def event_key(record):
    """Grouping identity only. Unknown time/config/id never creates a join."""
    rec = normalize_observation(record)
    if (rec['time_unit'] != 'utc-epoch-ms' or rec['event_time'] is None
            or rec['event_id'] is None or rec['config'] is None
            or not isinstance(rec.get('source'), str) or not rec['source']):
        return None
    observation_metadata(**{k: rec[k] for k in ('event_time', 'collected_at', 'config', 'event_id')})
    context = {k: rec.get(k) for k in ('environment', 'scope', 'principal')}
    return (rec['source'], rec['event_id'], rec['event_time'],
            rec['config']['id'], rec['config']['version'], encode(context))


def join_events(records):
    """Preserve every observation; group known same-event identities only.

    Collection times may differ. Joins do not merge provenance roots or count
    corroboration, and two unknown identities are never grouped together.
    """
    groups, index = [], {}
    for record in records:
        key = event_key(record)
        if key is None or key not in index:
            if key is not None:
                index[key] = len(groups)
            groups.append([normalize_observation(record)])
        else:
            groups[index[key]].append(normalize_observation(record))
    return groups
