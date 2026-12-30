import pytest

from model import CircularHubModel


@pytest.mark.parametrize("seed", range(5))
@pytest.mark.parametrize("params", [
    dict(hub_capacity=0), dict(hub_capacity=300),
    dict(hub_capacity=300, early_weeks=8),
])
def test_mass_balance_every_week(seed, params):
    m = CircularHubModel(rng=seed, **params)
    for _ in range(m.weeks):
        m.step()
        assert m.released == pytest.approx(m.reused + m.recycled + m.hub.stock)
        assert m.hub.stock <= m.hub.capacity + 1e-9
        assert 0 <= m.adoption <= 1
    assert all(p.closed for p in m.projects)
    assert m.demanded == pytest.approx(m.reused + m.bought_new)


def test_same_seed_same_result():
    assert CircularHubModel(rng=1).run() == CircularHubModel(rng=1).run()


def test_same_seed_same_agents_across_scenarios():
    a = CircularHubModel(rng=1, hub_capacity=0)
    b = CircularHubModel(rng=1, hub_capacity=300, early_weeks=8)
    assert [p.demand for p in a.projects] == [p.demand for p in b.projects]


def test_no_supply_means_no_reuse():
    m = CircularHubModel(rng=1, n_sites=0)
    for _ in range(m.weeks):
        m.step()
    assert m.reused == 0
    assert m.bought_new == pytest.approx(m.demanded)


def test_no_hub_means_nothing_via_hub():
    assert CircularHubModel(rng=1, hub_capacity=0).run()["via_hub_share"] == 0
