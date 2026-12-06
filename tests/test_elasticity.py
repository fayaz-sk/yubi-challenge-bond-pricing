import math
import random

import pytest

from yubi_bond.elasticity import (arc_elasticity, fit_constant_elasticity, optimal_price,
                                  revenue_signal)


def test_recovers_known_elasticity_exactly():
    prices = [90 + i for i in range(12)]
    qty = [5e6 * p ** -2.4 for p in prices]
    fit = fit_constant_elasticity(prices, qty)
    assert fit.elasticity == pytest.approx(-2.4, abs=1e-9) and fit.r2 == pytest.approx(1.0)


def test_noisy_fit_ci_covers_truth_and_is_seed_stable():
    rng = random.Random(11)
    p = [95 + rng.random() * 10 for _ in range(60)]
    q = [1e6 * x ** -3.0 * math.exp(rng.gauss(0, 0.05)) for x in p]
    fit = fit_constant_elasticity(p, q)
    assert fit.ci95[0] < -3.0 < fit.ci95[1]
    assert fit == fit_constant_elasticity(p, q)


def test_arc_elasticity_sign_and_symmetry():
    assert arc_elasticity(100, 1000, 101, 950) < 0
    assert arc_elasticity(100, 1000, 101, 950) == pytest.approx(arc_elasticity(101, 950, 100, 1000))


def test_optimal_price_and_degenerate_cases():
    assert optimal_price(50, -2.0) == pytest.approx(100.0)
    with pytest.raises(ValueError):
        optimal_price(50, -0.8)
    assert revenue_signal(-0.5) == "raise_price" and revenue_signal(-2) == "cut_price"


def test_fit_input_validation():
    with pytest.raises(ValueError):
        fit_constant_elasticity([1, 2], [1, 2])
    with pytest.raises(ValueError):
        fit_constant_elasticity([1, 1, 1], [1, 2, 3])
    with pytest.raises(ValueError):
        fit_constant_elasticity([1, 2, -3], [1, 2, 3])
