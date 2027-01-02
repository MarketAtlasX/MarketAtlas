"""Regression test for the hosted simulator and its stateless client."""
import pytest

from app.services.simulator_client import SimulatorClient


@pytest.mark.asyncio
async def test_embedded_report_preserves_the_requested_event_and_releases_memory():
    from simulator.api.routes import _scenario_store, _store

    client = SimulatorClient("embedded")
    created = await client.create_scenario({
        "title": "Supply disruption", "description": "",
        "events": [{"event_type": "chip_export_ban", "severity": 0.8}],
    })
    scenario_id = created["scenario_id"]
    assert created["scenario"]["injected_events"][0]["event_type"] == "chip_export_ban"
    result = await client.run_simulation({
        "scenario_id": scenario_id, "horizons": [30], "monte_carlo_runs": 5,
        "portfolio_allocation": {"technology": 1.0},
    })
    assert result["summary"]["total_horizons"] == 1
    assert result["report"]["portfolio_impact"]
    assert scenario_id not in _scenario_store
    assert scenario_id not in _store
