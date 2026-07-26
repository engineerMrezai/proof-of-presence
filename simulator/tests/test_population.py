import numpy as np

from config import load_config
from environment import is_online, prediction_error, sample_real_state
from population import build_population

CFG = load_config()


def _pop(seed=42):
    return build_population(CFG, np.random.default_rng(seed))


def test_counts_and_profiles():
    pop = _pop()
    assert len(pop) == CFG.num_students
    n_low = sum(s.is_low_profile for s in pop)
    assert n_low == round(CFG.num_students * CFG.low_profile_ratio)
    n_cheat = sum(s.is_cheater for s in pop)
    assert n_cheat == round(CFG.num_students * CFG.cheater_ratio)


def test_online_prob_matches_profile():
    for s in _pop():
        expected = CFG.low_online_prob if s.is_low_profile else CFG.high_online_prob
        assert s.online_prob == expected


def test_unique_wallets_and_reproducible():
    a, b = _pop(1), _pop(1)
    assert [s.address for s in a] == [s.address for s in b]
    assert len({s.address for s in a}) == len(a)


def test_real_state_in_unit_range():
    rng = np.random.default_rng(0)
    for s in _pop()[:10]:
        sr = sample_real_state(s, CFG.noise_sigma, rng)
        assert sr.shape == (3,) and np.all(sr >= 0.0) and np.all(sr <= 1.0)


def test_high_profile_online_more_than_low():
    rng = np.random.default_rng(7)
    pop = _pop()
    lows = [s for s in pop if s.is_low_profile]
    highs = [s for s in pop if not s.is_low_profile]

    def rate(group):
        vals = [is_online(s, sample_real_state(s, CFG.noise_sigma, rng), rng) for s in group for _ in range(20)]
        return np.mean(vals)

    assert rate(highs) > rate(lows)


def test_prediction_error_formula():
    assert prediction_error([1, 1, 1], [0, 0, 0], (0.4, 0.3, 0.3)) == 1.0
    assert prediction_error([0.5, 0.5, 0.5], [0.5, 0.5, 0.5], (0.4, 0.3, 0.3)) == 0.0
