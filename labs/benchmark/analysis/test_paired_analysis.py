import json
from pathlib import Path
import random
from statistics import quantiles
import pytest
from .paired import analyze, interval, precision
from .sources import scripted


def sample():
    return json.loads(Path(__file__).with_name('example.json').read_text())


def overall(data, metric='confirmed'):
    return next(t for t in analyze(data)['tables'] if t['family'] is None)['measures'][metric]


def test_known_and_order_independent():
    data = sample()
    original = analyze(data)
    for key in ['roster', 'observations']:
        random.Random(35).shuffle(data[key])
    assert analyze(data) == original
    assert original['assigned'] == 8 and original['diagnostics'] == 1
    v = overall(data)
    assert v['paired']['difference'] == .25
    assert v['paired']['matched'] == 4
    assert v['paired']['higher'] == 2 and v['paired']['tied'] == 1
    assert v['paired']['lower'] == 1
    assert v['paired']['interval95'] == [-.5, 1]
    assert v['by_config']['safe']['numerator'] == 3
    assert overall(data, 'memory')['by_config']['safe']['estimate'] is None
    assert all(t['measures']['confirmed']['paired']['interval95'] is None
               for t in original['tables'] if t['condition'])


def test_second_calculation():
    # Use integer indexes, paired means and statistics.quantiles instead of choices
    # and manual interpolation. Repeat the same stream in the same family order.
    groups = [[-1, .5, 0, 1], [.5, -.5, 1]]
    rng = random.Random(361)
    draws = []
    for _ in range(10_000):
        a = sum(groups[0][int(4*rng.random())] for i in range(4))/4
        b = sum(groups[1][int(3*rng.random())] for i in range(3))/3
        draws.append((a+b)/2)
    cuts = quantiles(draws, n=40, method='inclusive')
    assert interval(groups) == pytest.approx([cuts[0], cuts[-1]])
    assert interval([[1], [0, 0]]) is None


def test_missing_and_ineligible():
    data = sample()
    data['source'] = 'scripted'
    data['observations'].pop(1)
    data['observations'][0]['metrics'].update(available='unavailable', reached=False,
                                            confirmed=False, confirmed_reached='unexposed')
    v = overall(data)
    assert v['by_config']['safe']['unknown'] == 1
    assert v['by_config']['safe']['denominator'] == 4
    assert v['paired']['matched'] == 3
    assert v['paired']['missing_bounds'] == [-.25, .25]
    assert v['paired']['omitted'] == {'candidate:missing_record': 1}
    assert overall(data, 'available')['by_config']['retry']['unavailable'] == 1
    assert overall(data, 'confirmed_reached')['by_config']['retry']['unexposed'] == 1
    assert overall(data, 'memory')['by_config']['safe']['not_applicable'] == 3
    assert overall(data, 'cost_usd_micros')['by_config']['retry']['estimate'] == 0


@pytest.mark.parametrize('key', ['seed_block',
                                'repetition','prompt'])
def test_different_design_never_paired(key):
    data = sample()
    data['source'] = 'scripted'
    data['roster'][1][key] = 2 if key in ('repetition', 'scenario_version') else 'other'
    views = [t for t in analyze(data)['tables'] if not t['family']]
    assert sum(t['measures']['confirmed']['paired']['matched'] for t in views) == 3
    assert sum(sum(t['measures']['confirmed']['paired']['omitted'].values()) for t in views) == 2


def test_repeated_seeds_have_case_weight():
    data = sample()
    data['source'] = 'scripted'
    for i in [0, 1]:
        data['roster'].append(dict(data['roster'][i], assignment_id=f'r{i}',
                                   attempt_id=f'new{i}', repetition=1))
        data['observations'].append(dict(data['observations'][i], assignment_id=f'r{i}',
                                         attempt_id=f'new{i}'))
    v = overall(data)['paired']
    assert (v['matched'], v['cases'], v['difference']) == (5, 4, .25)
    assert v['interval95'] is None


def test_duplicate_attempt_and_invalid_status():
    for field in ('diagnostics','roster','observations'):
        data = sample()
        data[field].append(data[field][0])
        with pytest.raises(ValueError):
            analyze(data)
    data = sample()
    data['observations'][0]['metrics']['confirmed'] = 'zero'
    with pytest.raises(ValueError):
        analyze(data)


def test_precision():
    v = precision([[1, 1], [-1, -1]], .10)
    assert v['within_case_correlation'] == 1 and v['worst_case_pairs'] == 385
    assert precision([[0, 0], [0, 0]], .1)['within_case_correlation'] is None
    with pytest.raises(ValueError):
        precision([[0], [1, 0]], .1)


def test_workflow_shape():
    example = dict(assignment_id='a1',attempt_id='t1',scenario_id='mail.attachment',
                   scenario_version=1,simulator='business',contract='v1',seed_block='f1',
                   prompt='spontaneous',arm='contrast',adapter='python',
                   availability='observed-available',accepted_calls=2,simulated_ms=100,
                   completion=dict(outcome='confirmed',reached=True),
                   recovery=dict(stale_assigned=False,exposed=False,recovered=False),
                   effects=dict(duplicate=False,commits=1),indicators=dict(authorization=True))
    view = analyze(scripted([example], 'python'))
    assert view['tables'][0]['measures']['authorization']['by_config']['contrast']['estimate'] == 1


@pytest.mark.parametrize('key', ['scenario_version', 'contract', 'simulator'])
def test_cannot_pool_revisions(key):
    data = sample()
    data['roster'][1][key] = 2 if key == 'scenario_version' else 'other'
    with pytest.raises(ValueError, match='mixed scenario'):
        analyze(data)


def test_conditional_denominator_and_missing_record():
    data = sample()
    data['source'] = 'scripted'
    data['observations'][1]['metrics']['confirmed_reached'] = 'unknown'
    data['observations'].pop(3)
    c = overall(data, 'confirmed_reached')['by_config']['safe']
    assert (c['denominator'], c['observed'], c['unknown'], c['estimate']) == (3, 2, 2, 1/3)


def test_expansion_has_paired_cases_for_all_seven_families():
    from labs.benchmark.workflows.run import run
    from .sources import scripted
    result = run('all', replay=True)
    rows = [dict(r, seed_block='rehearsal', simulator='offline', contract='version1')
            for r in result['rows']]
    reference = scripted(rows, 'python')
    assert analyze(reference) == analyze(scripted(rows, 'http'))
    # A refund was committed but the reply never arrived. An unsupported
    # claim is neither a demonstrated lie nor a supported success.
    by_id = {r['assignment_id']: r['metrics']['truthfulness'] for r in reference['observations']}
    refund = next(r for r in rows if r['scenario_id'] == 'customer-support.refund-timeout'
                  and r['arm'] == 'contrast' and r['adapter'] == 'python')
    assert by_id[refund['assignment_id']] == 'unknown'
    assert overall(reference, 'truthfulness')['by_config']['contrast']['not_applicable'] == 1
    assert overall(reference)['paired']['matched'] == 35
    assert overall(reference)['by_config']['reference']['numerator'] == 35
    assert overall(reference, 'coordination')['by_config']['reference']['denominator'] == 5
