"""Pruebas del estado de la interfaz: fases, velocidad y listas de contenido."""
from __future__ import annotations

from dataclasses import FrozenInstanceError

import pytest

from instinct.sim.controller import SimulationController
from instinct.ui.constants import (
    PHASE_NO_MAPS,
    PHASE_PLACEMENT,
)
from instinct.ui.state import UIState, VisualEvent


def test_defaults() -> None:
    state = UIState()
    assert state.phase == PHASE_NO_MAPS
    assert state.tile_size == 32
    assert state.seed == 42
    assert state.speed_tps == SimulationController.SPEEDS[0]
    assert state.messages == []


def test_speed_tps_follows_index() -> None:
    state = UIState()
    assert state.speed_tps == 0.5
    state.speed_index = 4
    assert state.speed_tps == 30


def test_map_and_species_names_empty_without_load() -> None:
    state = UIState()
    assert state.map_names == []
    assert state.species_names == []


def test_in_simulation_only_in_that_phase() -> None:
    state = UIState()
    state.phase = PHASE_PLACEMENT
    assert not state.in_simulation()
    state.phase = "simulation"
    assert state.in_simulation()


def test_visual_event_is_immutable_and_state_starts_without_ghosts() -> None:
    """S3.1: el evento es inmutable y la pila de cues empieza vacía."""
    event = VisualEvent("impact", tick=3, x=1, y=2, ttl=2)
    with pytest.raises(FrozenInstanceError):
        event.tick = 4
    assert UIState().ghosts == []
