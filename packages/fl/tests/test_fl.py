import numpy as np
import pytest
import torch
from torch import nn

from aggregation import apply_delta, fedavg
from config import load_config
from inference import predict
from model import AttendanceMLP, new_weights
from training import train_local


@pytest.fixture(scope="module")
def cfg():
    return load_config()


def separable_data(n=60):
    rng = np.random.default_rng(0)
    low = rng.uniform(0.0, 0.4, size=(n // 2, 3))
    high = rng.uniform(0.6, 1.0, size=(n // 2, 3))
    X = np.vstack([low, high])
    Y = np.concatenate([np.zeros(n // 2), np.ones(n // 2)])
    return X, Y


def bce(weights, X, Y, hidden):
    model = AttendanceMLP(hidden)
    model.load_state_dict(weights)
    with torch.no_grad():
        x = torch.as_tensor(X, dtype=torch.float32).reshape(-1, 3)
        y = torch.as_tensor(Y, dtype=torch.float32).reshape(-1, 1)
        return float(nn.BCELoss()(model(x), y))


def test_model_output_shape_and_range(cfg):
    h = cfg.model.hidden_neurons
    model = AttendanceMLP(h)
    out = model(torch.rand(5, 3))
    assert out.shape == (5, 1)
    assert torch.all(out >= 0.0) and torch.all(out <= 1.0)


def test_new_weights_reproducible():
    a = new_weights(8, seed=1)
    b = new_weights(8, seed=1)
    for k in a:
        assert torch.equal(a[k], b[k])


def test_train_local_returns_matching_delta_keys(cfg):
    g = new_weights(cfg.model.hidden_neurons, seed=2)
    X, Y = separable_data()
    delta = train_local(g, X, Y, cfg.training.epochs, cfg.training.learning_rate, cfg.model.hidden_neurons)
    assert set(delta.keys()) == set(g.keys())
    assert any(torch.any(delta[k] != 0) for k in delta)


def test_train_local_reduces_loss(cfg):
    h = cfg.model.hidden_neurons
    g = new_weights(h, seed=3)
    X, Y = separable_data()
    before = bce(g, X, Y, h)
    delta = train_local(g, X, Y, epochs=2, lr=0.5, hidden_neurons=h)
    after = bce(apply_delta(g, delta), X, Y, h)
    assert after < before


def test_train_local_deterministic(cfg):
    g = new_weights(cfg.model.hidden_neurons, seed=4)
    X, Y = separable_data()
    d1 = train_local(g, X, Y, 2, 0.1, cfg.model.hidden_neurons)
    d2 = train_local(g, X, Y, 2, 0.1, cfg.model.hidden_neurons)
    for k in d1:
        assert torch.equal(d1[k], d2[k])


def test_fedavg_is_simple_mean():
    d1 = {"w": torch.tensor([2.0, 4.0])}
    d2 = {"w": torch.tensor([4.0, 8.0])}
    avg = fedavg([d1, d2])
    assert torch.equal(avg["w"], torch.tensor([3.0, 6.0]))


def test_fedavg_rejects_empty():
    with pytest.raises(ValueError):
        fedavg([])


def test_apply_delta_adds():
    g = {"w": torch.tensor([1.0, 1.0])}
    avg = {"w": torch.tensor([3.0, 6.0])}
    assert torch.equal(apply_delta(g, avg)["w"], torch.tensor([4.0, 7.0]))


def test_predict_range_and_shape(cfg):
    g = new_weights(cfg.model.hidden_neurons, seed=5)
    p = predict(g, np.random.default_rng(0).uniform(0, 1, size=(7, 3)), cfg.model.hidden_neurons)
    assert p.shape == (7,)
    assert np.all(p >= 0.0) and np.all(p <= 1.0)
