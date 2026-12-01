"""Normalize model-selected partition parameters without inventing defaults."""
from __future__ import annotations

import re
import unicodedata


class PartitionArgsError(ValueError):
    def __init__(self, code, detail):
        self.code = code
        self.detail = detail
        super().__init__(f'{code}: {detail}')


def key(value):
    return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold())
                   if c.isalnum() and not unicodedata.combining(c))


def normalize_partition_args(args, metrics, max_rows=2000):
    if not isinstance(args, dict):
        raise PartitionArgsError('PARTITION-ARGUMENTS', 'Expected an object.')
    # Accept equivalent spellings, but never discard conflicting parameters.
    aliases = {'count': 'groups', 'group_count': 'groups', 'num_groups': 'groups',
               'number_of_groups': 'groups', 'balance_by': 'metric',
               'column': 'metric', 'captains': 'leaders'}
    normalized = {}
    for field, value in args.items():
        field = aliases.get(field, field)
        if field not in ('groups', 'metric', 'leaders', 'include_names'):
            raise PartitionArgsError('PARTITION-UNEXPECTED-FIELD', 'Use groups, metric, leaders, include_names.')
        if field in normalized and normalized[field] != value:
            raise PartitionArgsError('PARTITION-CONFLICT', 'Conflicting values for an argument.')
        normalized[field] = value

    count = normalized.get('groups')
    if isinstance(count, str) and re.fullmatch(r'[0-9]{1,2}', count.strip()):
        count = int(count.strip())
    elif type(count) is float and count.is_integer() and 2 <= count <= 12:
        count = int(count)
    if type(count) is not int or not 2 <= count <= 12:
        raise PartitionArgsError('PARTITION-GROUPS', 'groups must be an integer between 2 and 12.')

    lookup = {key(name): name for name in metrics}
    lookup.update({key(label): name for name, label in metrics.items()})
    # Common names for the same numeric column, not different metrics.
    for alias, canonical in {'kill': 'kills', 'abate': 'kills', 'abates': 'kills',
                             'killcount': 'kills', 'totalkills': 'kills',
                             'power': 'total_power', 'poder': 'total_power',
                             'podertotal': 'total_power', 'totalpower': 'total_power'}.items():
        if canonical in metrics:
            lookup.setdefault(alias, canonical)
    raw_metric = normalized.get('metric')
    metric = lookup.get(key(raw_metric)) if isinstance(raw_metric, str) else None
    if metric is None:
        raise PartitionArgsError('PARTITION-METRIC', 'Use a numeric column or metric key from the tool schema.')

    leaders = normalized.get('leaders')
    if leaders is None:
        leaders = []
    elif isinstance(leaders, str):
        leaders = re.split(r'[,;\n、，]|\s+(?:and|e|ve)\s+', leaders, flags=re.I)
    if not isinstance(leaders, list) or any(not isinstance(n, str) or not n.strip() for n in leaders):
        raise PartitionArgsError('PARTITION-LEADERS-FORMAT', 'leaders must be a list of nonempty player names.')
    leaders = [n.strip() for n in leaders]
    if leaders and len(leaders) != count:
        raise PartitionArgsError('PARTITION-LEADERS-COUNT', 'Supply exactly one leader per group, or omit leaders only if none were requested.')
    if len({key(n) for n in leaders}) != len(leaders):
        raise PartitionArgsError('PARTITION-LEADERS-DUPLICATE', 'Each leader must be different.')

    include = normalized.get('include_names')
    if include == []:
        include = None  # Schema documents an empty list as all rows.
    if include is not None:
        if (not isinstance(include, list) or len(include) > max_rows
                or any(not isinstance(n, str) or not n.strip() for n in include)):
            raise PartitionArgsError('PARTITION-SELECTION', 'include_names must be a list of actual player names, or omitted for all rows.')
        include = [n.strip() for n in include]
        if len(set(include)) != len(include):
            raise PartitionArgsError('PARTITION-SELECTION-DUPLICATE', 'include_names cannot contain duplicates.')
    return count, metric, leaders, include


def run_with_partition_repair(payload, send, execute, allow_retry=None):
    """One bounded repair using validation feedback; never change the user request."""
    try:
        return execute(send(payload))
    except PartitionArgsError as exc:
        if allow_retry is None or not allow_retry():
            raise
        revised = dict(payload)
        revised['messages'] = [dict(m) for m in payload['messages']]
        revised['messages'][0]['content'] += (
            '\nYour previous partition tool arguments were rejected: ' + str(exc)
            + ' Correct only the invalid arguments using the spreadsheet metadata and latest user request. '
            'Preserve the requested metric, group count, named leaders and selected population. '
            'Do not silently drop any constraint.'
        )
        return execute(send(revised))
