from __future__ import annotations

import pandas as pd
import pytest

from budget_allocation.simulation import simulate


@pytest.fixture(scope="session")
def fair_market() -> pd.DataFrame:
    """Spend does not react to demand: the regression should already be right."""
    return simulate(demand_following=0.0)


@pytest.fixture(scope="session")
def demand_led_market() -> pd.DataFrame:
    """Spend chases demand: the regression is too high by construction."""
    return simulate(demand_following=1.0)
