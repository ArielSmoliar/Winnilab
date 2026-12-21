"""Paired comparisons on an explicit roster. Only the case is resampled."""
from collections import Counter, defaultdict
from math import ceil, sqrt
from random import Random
from statistics import mean, variance

from labs.benchmark.pilot.scoring import STALE

SCHEMA = 'winnilab-pairs/1'
DRAWS, SEED = 10_000, 361
STATES = ('unavailable', 'unexposed', 'unknown', 'not_applicable')
OVER_ASSIGNED = ('available', 'reached', 'confirmed', 'duplicate')
BINARY = OVER_ASSIGNED + (
    'confirmed_reached', 'duplicate_committed', 'recovered_stale', 'recovered_exposed',
    'authorization', 'memory', 'adaptation', 'coordination', 'truthfulness')
QUANTITIES = ('calls', 'simulated_ms', 'cost_usd_micros')
METRICS = BINARY + QUANTITIES
KEYS = ('scenario_id', 'scenario_version', 'simulator', 'contract', 'seed_block', 'repetition')


def interval(by_family):
    """Linear percentile interpolation. Draw whole cases within each family."""
    if not by_family or any(len(v) < 2 for v in by_family):
        return None
    rng = Random(SEED)
    samples = []
    for _ in range(DRAWS):
        means = [sum(rng.choices(v, k=len(v))) / len(v) for v in by_family]
        samples.append(sum(means) / len(means))
    samples.sort()

    def percentile(q):
        at = (DRAWS - 1) * q
        i = int(at)
        return samples[i] + (samples[i + 1] - samples[i]) * (at - i)
    return [percentile(.025), percentile(.975)]


def missing_metrics(scenario_id):
    """The roster determines stale eligibility even when no trace survived."""
    metrics = dict.fromkeys(METRICS, 'missing_record')
    if scenario_id.split('.')[1] in STALE:
        metrics['recovered_stale'] = 'unknown'
    else:
        metrics.update(recovered_stale='not_applicable', recovered_exposed='not_applicable')
    return metrics


def describe(rows, metric):
    observed = [x for x in rows if not isinstance(x, str)]
    statuses = Counter(x for x in rows if isinstance(x, str))
    eligible = len(rows) if metric in OVER_ASSIGNED else len(observed)
    if metric in ('confirmed_reached', 'duplicate_committed', 'recovered_stale', 'recovered_exposed'):
        # Explicit unknown means an eligible event with an unresolved outcome.
        # A missing record alone cannot establish service reach, commit or exposure.
        eligible += statuses['unknown']
    statuses['unknown'] += statuses['missing_record']
    total = sum(observed)
    return dict(assigned=len(rows), observed=len(observed), denominator=eligible,
                numerator=total if eligible or metric in BINARY else None,
                estimate=total / eligible if eligible else None,
                coverage=len(observed) / len(rows) if rows else None,
                **{key: statuses[key] for key in STATES})


def comparison(pairs, metric, infer):
    """The two sides may be missing entirely or ineligible for just this metric."""
    values = defaultdict(list)
    omitted = Counter()
    wins = Counter()
    for key, pair in sorted(pairs.items()):
        sides = [pair.get(i, {}).get(metric, 'absent_arm') for i in (0, 1)]
        # No opportunity on either side, e.g. recovery on normal delivery.
        if all(v == 'not_applicable' for v in sides):
            omitted['not_applicable'] += 1
            continue
        missing = [f'{arm}:{v}' for arm, v in zip(('baseline', 'candidate'), sides)
                   if isinstance(v, str)]
        if missing:
            omitted[','.join(missing)] += 1
            difference = None
        else:
            difference = sides[1] - sides[0]
            wins['higher' if difference > 0 else 'lower' if difference < 0 else 'tied'] += 1
        # Seeds, repetitions and arms stay together inside the same case.
        values[key[0]].append(difference)

    def strata(fill):
        groups = defaultdict(list)
        for case, differences in sorted(values.items()):
            family = case.split('.')[0]
            valid = [x if x is not None else fill for x in differences]
            valid = [x for x in valid if x is not None]
            if valid:
                groups[family].append(mean(valid))
        return [groups[f] for f in sorted(groups)]

    def weighted(groups):
        return mean(map(mean, groups)) if groups else None

    estimates = strata(None)
    bounds = [weighted(strata(limit)) for limit in (-1, 1)] if metric in BINARY and values else None
    if not infer:
        reason = 'scripted'
    elif len(estimates) != len({s.split('.')[0] for s in values}):
        reason = 'unmatched_family'
    elif not estimates or min(map(len, estimates)) < 2:
        reason = 'fewer_than_two_cases_per_family'
    else:
        reason = None
    return dict(matched=sum(wins.values()), omitted=dict(omitted),
                higher=wins['higher'], lower=wins['lower'], tied=wins['tied'],
                cases=sum(map(len, estimates)), difference=weighted(estimates),
                missing_bounds=bounds, interval95=None if reason else interval(estimates),
                suppressed=reason)


def _label(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('expected a nonempty label')
    return value


def _number(value):
    if type(value) is not int or value < 0:
        raise ValueError('expected a nonnegative integer')
    return value


def _measures(record):
    if set(record) != set(METRICS):
        raise ValueError('identify missing or inapplicable measures explicitly')
    for name, value in record.items():
        if value in STATES:
            continue
        if name in BINARY:
            if type(value) is not bool:
                raise ValueError(f'{name} needs a boolean or evidence status')
        else:
            _number(value)
    return record


def analyze(data):
    """Group a frozen two-arm comparison without dropping unmatched observations."""
    if data['format'] != SCHEMA or data['source'] not in ('synthetic', 'live', 'scripted'):
        raise ValueError('unsupported analysis version or source')
    arms = [_label(data[k]) for k in ('baseline', 'candidate')]
    if arms[0] == arms[1] or not data['roster']:
        raise ValueError('supply distinct configurations and a nonempty roster')
    assignments, attempts, cells = {}, set(), set()
    revisions = {}
    batches = defaultdict(dict)
    for item in data['roster']:
        assignment = _label(item['assignment_id'])
        attempt = _label(item['attempt_id'])
        prompt = _label(item['prompt'])
        side = arms.index(item['configuration'])
        key = tuple(item[k] for k in KEYS)
        if len(key[0].split('.')) != 2 or not all(key[0].split('.')):
            raise ValueError('expected family.condition')
        for field in (key[2], key[3], key[4]):
            _label(field)
        _number(key[1])
        _number(key[-1])
        if assignment in assignments or attempt in attempts or (prompt, key, side) in cells:
            raise ValueError('duplicate assignment, attempt or matched cell')
        version = key[1:4]
        if revisions.setdefault((prompt, key[0]), version) != version:
            raise ValueError('mixed scenario revision, simulator or contract in one comparison')
        cells.add((prompt, key, side))
        assignments[assignment] = (prompt, key, side, attempt)
        attempts.add(attempt)
    results = {}
    for record in data['observations']:
        ident = record['assignment_id']
        if ident in results or assignments[ident][-1] != record['attempt_id']:
            raise ValueError('duplicate or mismatched primary observation')
        results[ident] = _measures(record['metrics'])
    diagnostic_ids = set()
    for retry in data.get('diagnostics', []):
        ident = retry['assignment_id']
        attempt = _label(retry['attempt_id'])
        if (attempt in attempts or ident in diagnostic_ids or
                assignments[ident][-1] != retry['original_attempt_id']):
            raise ValueError('invalid diagnostic link')
        diagnostic_ids.add(ident)
        attempts.add(attempt)

    for ident in sorted(assignments):
        prompt, key, side, _ = assignments[ident]
        metrics = results[ident] if ident in results else missing_metrics(key[0])
        family, condition = key[0].split('.')
        for level in [(None, None), (family, None), (family, condition)]:
            batches[prompt, *level].setdefault(key, {})[side] = metrics
    tables = []
    for (prompt, family, condition), pairs in sorted(batches.items(), key=lambda x: str(x[0])):
        columns = {}
        for metric in METRICS:
            columns[metric] = dict(
                by_config={arm: describe([p[i][metric] for p in pairs.values() if i in p], metric)
                           for i, arm in enumerate(arms)},
                paired=comparison(pairs, metric, data['source'] != 'scripted'))
        tables.append(dict(prompt=prompt, family=family, condition=condition, measures=columns))
    return dict(format='winnilab-estimates/1', source=data['source'], baseline=arms[0],
                candidate=arms[1], primary='spontaneous/confirmed', assigned=len(assignments),
                missing_records=len(assignments)-len(results), diagnostics=len(diagnostic_ids),
                bootstrap=dict(unit='case within family', draws=DRAWS, seed=SEED),
                tables=tables)


def precision(blocks, target):
    """Balanced, disjoint calibration data only. Estimate dependence, never top up a trial."""
    if (len(blocks) < 2 or len(blocks[0]) < 2 or len(set(map(len, blocks))) != 1
            or not 0 < target <= 1 or any(d not in (-1, 0, 1) for b in blocks for d in b)):
        raise ValueError('need a target and balanced case blocks of paired binary differences')
    repeats = len(blocks[0])
    within = mean(map(variance, blocks))
    case_variance = variance(map(mean, blocks))
    between = max(0, case_variance - within / repeats)
    total = within + between
    return dict(case_count=len(blocks), repeats=repeats, variance_of_case_means=case_variance,
                within_case_correlation=between / total if total else None,
                approximate_half_width=1.96 * sqrt(case_variance / len(blocks)),
                worst_case_pairs=ceil((1.96 / target)**2))
