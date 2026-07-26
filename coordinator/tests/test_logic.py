import numpy as np
import pytest

from config import load_config
from service.state import CoordinatorState
from utils.s_hat_update import update_s_hat
from utils.scoring import utility, v_value
from utils.selection import select


def test_config_defaults():
    cfg = load_config()
    assert cfg.selection.num_selected == 20
    assert cfg.selection.beta1 == 0.5 and cfg.selection.beta2 == 0.5
    assert cfg.selection.greedy_ratio == 0.6
    assert cfg.s_hat.eta == 0.1


def test_s_hat_update_present():
    s = np.array([0.5, 0.5, 0.5])
    out = update_s_hat(s, y=1, eta=0.1)
    assert np.allclose(out, 0.5 + 0.1 * (1 - 0.5))


def test_s_hat_update_absent():
    s = np.array([0.5, 0.5, 0.5])
    out = update_s_hat(s, y=0, eta=0.1)
    assert np.allclose(out, 0.5 - 0.1 * 0.5)


def test_s_hat_update_clips():
    assert np.all(update_s_hat(np.array([1.0, 1.0, 1.0]), 1, 0.1) <= 1.0)
    assert np.all(update_s_hat(np.array([0.0, 0.0, 0.0]), 0, 0.1) >= 0.0)


def test_v_value_only_over_selected():
    assert v_value(attended_count=0, selected_count=0) == 0.0
    assert v_value(attended_count=3, selected_count=4) == 0.75


def test_utility_formula():
    assert utility(0.8, 0.5, 0.5, 0.5) == pytest.approx(0.65)


def test_state_cold_start_random_in_range():
    state = CoordinatorState(eta=0.1, rng=np.random.default_rng(42))
    state.register(0, "0xabc")
    s = state.s_hat(0)
    assert s.shape == (3,) and np.all(s >= 0.0) and np.all(s <= 1.0)


def test_state_reproducible_cold_start():
    a = CoordinatorState(0.1, np.random.default_rng(1))
    b = CoordinatorState(0.1, np.random.default_rng(1))
    a.register(0, "x")
    b.register(0, "x")
    assert np.allclose(a.s_hat(0), b.s_hat(0))


def test_record_session_end_updates_history_and_v():
    state = CoordinatorState(0.1, np.random.default_rng(0))
    state.register(0, "x")
    state.record_session_end(0, attended=1)
    state.record_session_end(0, attended=0)
    assert state.v_value(0) == 0.5


def test_unselected_student_untouched():
    state = CoordinatorState(0.1, np.random.default_rng(0))
    state.register(0, "x")
    before = state.s_hat(0).copy()
    # never call record_session_end for id 0
    assert np.array_equal(state.s_hat(0), before)
    assert state.v_value(0) == 0.0


def test_selection_exact_split():
    cands = list(range(20))
    u = {i: float(i) for i in cands}
    rng = np.random.default_rng(0)
    picked = select(cands, u, k=10, greedy_ratio=0.6, rng=rng)
    assert len(picked) == 10
    assert len(set(picked)) == 10
    greedy = picked[:6]
    assert greedy == [19, 18, 17, 16, 15, 14]  # top-6 by U


def test_selection_takes_all_when_few_candidates():
    cands = [1, 2, 3]
    u = {1: 0.1, 2: 0.2, 3: 0.3}
    picked = select(cands, u, k=20, greedy_ratio=0.6, rng=np.random.default_rng(0))
    assert sorted(picked) == [1, 2, 3]


def test_selection_reproducible():
    cands = list(range(50))
    u = {i: float(i % 7) for i in cands}
    a = select(cands, u, 20, 0.6, np.random.default_rng(3))
    b = select(cands, u, 20, 0.6, np.random.default_rng(3))
    assert a == b


def test_selection_no_duplicates_between_greedy_and_random():
    cands = list(range(30))
    u = {i: float(i) for i in cands}
    picked = select(cands, u, 20, 0.6, np.random.default_rng(5))
    assert len(picked) == len(set(picked)) == 20
