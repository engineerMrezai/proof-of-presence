import numpy as np

from simulator.state import sample_attendance, sample_real_state
from simulator.student import build_students


def test_student_count_and_profile_ratio(cfg, students):
    assert len(students) == cfg.simulation.num_students
    n_low = sum(s.is_low_profile for s in students)
    assert n_low == round(cfg.simulation.num_students * cfg.simulation.low_profile_ratio)


def test_online_prob_matches_profile(cfg, students):
    for s in students:
        expected = cfg.simulation.low_online_prob if s.is_low_profile else cfg.simulation.high_online_prob
        assert s.online_prob == expected


def test_unique_wallets_and_valid_addresses(students):
    addrs = {s.address for s in students}
    keys = {s.private_key for s in students}
    assert len(addrs) == len(students)
    assert len(keys) == len(students)
    assert all(s.address.startswith("0x") and len(s.address) == 42 for s in students)


def test_reproducible_wallets(cfg):
    a = build_students(cfg, np.random.default_rng(cfg.simulation.seed))
    b = build_students(cfg, np.random.default_rng(cfg.simulation.seed))
    assert [s.address for s in a] == [s.address for s in b]


def test_base_state_in_unit_range(students):
    for s in students:
        assert s.base_state.shape == (3,)
        assert np.all(s.base_state >= 0.0) and np.all(s.base_state <= 1.0)


def test_real_state_in_unit_range(cfg, students):
    rng = np.random.default_rng(0)
    for s in students[:10]:
        sr = sample_real_state(s, cfg.simulation.noise_sigma, rng)
        assert sr.shape == (3,)
        assert np.all(sr >= 0.0) and np.all(sr <= 1.0)


def test_attendance_is_binary(cfg, students):
    rng = np.random.default_rng(1)
    for s in students[:20]:
        sr = sample_real_state(s, cfg.simulation.noise_sigma, rng)
        y = sample_attendance(s, sr, rng)
        assert y in (0, 1)


def test_high_profile_attends_more_than_low(cfg, students):
    rng = np.random.default_rng(7)
    lows = [s for s in students if s.is_low_profile]
    highs = [s for s in students if not s.is_low_profile]

    def mean_attend(group):
        vals = []
        for s in group:
            for _ in range(50):
                sr = sample_real_state(s, cfg.simulation.noise_sigma, rng)
                vals.append(sample_attendance(s, sr, rng))
        return np.mean(vals)

    assert mean_attend(highs) > mean_attend(lows)
