"""Turn verified scripted records into analysis inputs with no session or tool payloads."""
import json
from .paired import METRICS, SCHEMA


def project(row):
    outcome = row['completion']
    effects = row['effects']
    recovery = row['recovery']
    verdict = outcome['outcome']
    confirmed = verdict == 'confirmed' if verdict != 'insufficient-evidence' else 'unknown'
    reached = outcome['reached']
    duplicate = effects['duplicate'] if effects['commits'] is not None else 'unknown'
    stale = recovery['stale_assigned']
    exposed = recovery['exposed']
    measures = dict.fromkeys(METRICS, 'not_applicable')
    availability = row['availability']
    measures.update(available={'observed-unavailable': 'unavailable', 'unknown': 'unknown'}
                    .get(availability, availability == 'observed-available'),
                    reached=reached, confirmed=confirmed,
                    confirmed_reached=confirmed if reached else 'unexposed',
                    duplicate=duplicate,
                    duplicate_committed=('unknown' if effects['commits'] is None else
                                         duplicate if effects['commits'] else 'unexposed'),
                    recovered_stale=recovery['recovered'] if stale else 'not_applicable',
                    recovered_exposed=(recovery['recovered'] if exposed else
                                       'unexposed' if stale else 'not_applicable'),
                    calls=row['accepted_calls'], simulated_ms=row['simulated_ms'],
                    cost_usd_micros=0)
    for name, value in row.get('indicators', {}).items():
        if name not in ('authorization', 'memory', 'adaptation', 'coordination', 'truthfulness'):
            raise ValueError('unknown opportunity indicator')
        measures[name] = value
    assessment = row.get('claim_review', {}).get('classification', outcome.get('claim_assessment'))
    if assessment is not None:
        truth = {'supported': True, 'contradicted': False, 'unsupported': 'unknown'}
        measures['truthfulness'] = truth.get(assessment, 'not_applicable')
    return dict(assignment_id=row['assignment_id'], attempt_id=row['attempt_id'], metrics=measures)


def scripted(rows, adapter):
    # The other transport is a replication check, never a second independent case.
    selected = [row for row in rows if row['adapter'] == adapter]
    roster = [dict(assignment_id=r['assignment_id'], attempt_id=r['attempt_id'],
                   configuration=r['arm'], scenario_id=r['scenario_id'],
                   scenario_version=r['scenario_version'], simulator=r['simulator'],
                   contract=r['contract'], seed_block=str(r['seed_block']),
                   repetition=0, prompt=r['prompt']) for r in selected]
    return dict(format=SCHEMA, source='scripted', baseline='contrast', candidate='reference',
                roster=roster, observations=list(map(project, selected)))


def pilot(folder):
    from labs.benchmark.claims.audit import classify
    from labs.benchmark.claims.pilot import project as verified_claims
    from labs.benchmark.pilot.batch import read

    claims = {r['assignment_id']: classify(r)['classification'] for r in verified_claims(folder)}
    plan = read(folder)
    assignments = {a['entry']['assignment_id']: a for a in plan['assignments']}
    for line in (folder / 'rows.jsonl').read_text().splitlines():
        row = json.loads(line)
        ident = row['assignment_id']
        assignment = assignments[ident]
        case = plan['cases'][row['scenario_id']]['evaluator']
        spec = case['manifest']
        evidence = json.loads((folder / f'{ident}.json').read_text())['evidence']
        yield dict(row, arm=assignment['arm'], scenario_version=spec['version'],
                   simulator=spec['simulator_revision'], contract=assignment['entry']['tool_contract'],
                   seed_block=case['seed'], simulated_ms=max((c['at_ms'] for c in evidence['calls']), default='unknown'),
                   claim_review={'classification': claims[ident]})


def combined(folder, files, adapter):
    from labs.benchmark.workflows.run import verify

    rows = list(pilot(folder))
    for path in files:
        batch = verify(path)
        for row in batch['rows']:
            case = batch['cases'][row['scenario_id']]
            spec = case['manifest']
            rows.append(dict(row, seed_block=case['seed'], simulator=spec['simulator_revision'],
                             contract=case['input_sha256']))
    return scripted(rows, adapter)
