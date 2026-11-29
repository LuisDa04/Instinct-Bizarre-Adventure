"""Adaptador UI-only de eventos visuales (S3.1-S3.3).

La Puerta C elige una señal de impacto compartida: `attack` y `consume`
no escriben log y solo se ven como pérdida extra de salud, así que el
adaptador emite un único cue `impact` sin prometer distinguirlos. El
ictus exige que el mensaje contenga `línea`; un `RuntimeError` cae al
sistema (solo muerte).
"""
from __future__ import annotations

from types import SimpleNamespace

from instinct.sim.engine import TickReport
from instinct.ui.visual_events import (
    derive_visual_events,
    prune_visual_events,
    visual_state,
)


def _creature(
    *,
    x: int = 1,
    y: int = 1,
    health: int = 100,
    age: int = 0,
    wait: int = 0,
    lifespan: int = 200,
    name: str = "Uruk",
    faction: str = "isengard",
) -> SimpleNamespace:
    """Criatura de prueba con los campos que lee el adaptador."""
    return SimpleNamespace(
        x=x,
        y=y,
        health=health,
        age=age,
        lifespan=lifespan,
        wait_remaining=wait,
        name=name,
        faction=faction,
    )


def _report(tick: int, *, deaths: int = 0, births: int = 0) -> TickReport:
    return TickReport(tick=tick, deaths=deaths, births=births)


def _kinds(events: list) -> list[str]:
    return [event.kind for event in events]


# ---------------------------------------------------------------------------
# S3.2 / S3.3: derivación desde TickReport + diff de referencias
# ---------------------------------------------------------------------------


def test_step_report_tick_and_counts_are_consumed() -> None:
    """El tick del evento viene del TickReport, no del reloj ni del render."""
    before = {1: _creature()}
    after = {1: _creature(health=99)}
    events = derive_visual_events(
        report=_report(17), before=before, after=after, messages=[]
    )
    assert events
    assert all(event.tick == 17 for event in events)


def test_impact_cue_is_shared_by_attack_consume_and_reproduce_cost() -> None:
    """Colisión documentada: damage y coste de cría dan el mismo cue.

    `attack` y `consume` comparten `strike()` y no escriben log; el coste
    de `reproduce` también resta salud. El adaptador no promete distinguir
    la causa: emite un solo `impact` en la casilla que perdió salud.
    """
    before = {1: _creature(health=100)}
    after = {1: _creature(health=88)}  # -12: -= 1 del tick + golpe
    events = derive_visual_events(
        report=_report(4), before=before, after=after, messages=[]
    )
    assert _kinds(events).count("impact") == 1
    assert not any(kind in _kinds(events) for kind in ("attack", "consume"))

    newborn = _creature(x=2, y=1, health=20, age=0)
    after[2] = newborn
    after[1] = _creature(health=80)  # -20: coste de cría, no golpe
    events = derive_visual_events(
        report=_report(4, births=1), before=before, after=after, messages=[]
    )
    assert _kinds(events).count("impact") == 1
    assert _kinds(events).count("spark") == 1


def test_consume_that_nets_health_gain_shows_no_impact() -> None:
    """Riesgo residual: la señal mira la pérdida neta, no la acción."""
    before = {1: _creature(health=100)}
    after = {1: _creature(health=105)}  # consume con heal >= damage
    events = derive_visual_events(
        report=_report(4), before=before, after=after, messages=[]
    )
    assert "impact" not in _kinds(events)


def test_ictus_requires_line_in_log_but_runtime_error_is_plain_death() -> None:
    """Solo `ExecutionError` incluye `línea`; un RuntimeError cae a sistema."""
    before = {1: _creature(health=3)}
    with_line = derive_visual_events(
        report=_report(5, deaths=1),
        before=before,
        after={},
        messages=["Uruk: línea 12: fallo al percibir"],
    )
    assert "ictus" in _kinds(with_line)
    assert "death" in _kinds(with_line)

    runtime = derive_visual_events(
        report=_report(5, deaths=1),
        before=before,
        after={},
        messages=["Uruk: fallo de percepción"],
    )
    assert "ictus" not in _kinds(runtime)
    assert "death" in _kinds(runtime)


def test_roar_comes_from_ruge_log_not_from_health_delta() -> None:
    before = {1: _creature()}
    after = {1: _creature(health=99)}
    events = derive_visual_events(
        report=_report(6),
        before=before,
        after=after,
        messages=["Uruk ruge: menacing"],
    )
    roars = [event for event in events if event.kind == "roar"]
    assert len(roars) == 1
    assert (roars[0].x, roars[0].y) == (1, 1)


def test_log_without_id_attributes_roar_to_first_homonym() -> None:
    """El log no lleva id: se fija la primera coincidencia por casefold."""
    first = _creature(x=1, y=1, name="Gemelo")
    second = _creature(x=3, y=2, name="gemelo")
    events = derive_visual_events(
        report=_report(6),
        before={1: first, 2: second},
        after={1: first, 2: second},
        messages=["Gemelo ruge: hola"],
    )
    roar = next(event for event in events if event.kind == "roar")
    assert (roar.x, roar.y) == (first.x, first.y)


def test_births_create_a_spark_with_parent_species_and_age() -> None:
    before = {1: _creature(health=100, age=120)}
    newborn = _creature(x=2, y=1, health=20, age=0)
    events = derive_visual_events(
        report=_report(7, births=1),
        before=before,
        after={1: before[1], 2: newborn},
        messages=[],
    )
    sparks = [event for event in events if event.kind == "spark"]
    assert len(sparks) == 1
    assert (sparks[0].x, sparks[0].y, sparks[0].ttl) == (2, 1, 2)
    assert sparks[0].name == "Uruk" and sparks[0].lifespan == 200
    assert visual_state(events, 7, 2, 1, newborn) == "reproduce"


def test_death_keeps_final_position_and_veterancy() -> None:
    """`engine.kill()` no limpia la referencia; el diff por id la conserva."""
    victim = _creature(x=3, y=2, health=80, age=199)
    events = derive_visual_events(
        report=_report(8, deaths=1),
        before={9: victim},
        after={},
        messages=[],
    )
    victims = [event for event in events if event.kind == "death"]
    assert len(victims) == 1
    ghost = victims[0]
    victim.health = -1  # el motor sigue mutando el objeto retenido
    assert (ghost.x, ghost.y) == (3, 2)
    assert ghost.age == 199 and ghost.lifespan == 200


def test_wait_and_idle_come_from_turn_state_without_events() -> None:
    waiting = _creature(wait=2)
    assert visual_state([], 9, 1, 1, waiting) == "wait"
    assert visual_state([], 9, 1, 1, _creature()) == "idle"


def test_hurt_is_the_basal_attrition_and_yields_to_stronger_states() -> None:
    before = {1: _creature(health=100, wait=1)}
    after = {1: _creature(health=99, wait=1)}
    events = derive_visual_events(
        report=_report(10), before=before, after=after, messages=[]
    )
    assert "hurt" in _kinds(events)
    # El estado de espera gana sobre el desgaste basal.
    assert visual_state(events, 10, 1, 1, after[1]) == "wait"


def test_ictus_shape_wins_over_death_and_impact_in_the_same_cell() -> None:
    events = [
        derive_visual_events(
            report=_report(11, deaths=1),
            before={1: _creature(health=5)},
            after={},
            messages=["Uruk: línea 2: fallo"],
        )
    ][0]
    events.append(
        type(events[0])("impact", tick=11, x=1, y=1, ttl=2)
    )
    assert visual_state(events, 11, 1, 1, None) == "ictus"


# ---------------------------------------------------------------------------
# S3.1 / S3.6: ciclo de vida por tick, congelado en pausa
# ---------------------------------------------------------------------------


def test_events_disappear_after_one_or_two_tick_differences() -> None:
    event_cls = type(
        derive_visual_events(
            report=_report(1),
            before={1: _creature()},
            after={1: _creature(health=99)},
            messages=[],
        )[0]
    )
    events = [
        event_cls("impact", tick=1, x=1, y=1, ttl=2),
        event_cls("hurt", tick=1, x=2, y=1, ttl=1),
    ]
    prune_visual_events(events, 2)
    # ttl=2 vive en los ticks 1 y 2; ttl=1 solo en el tick 1.
    assert _kinds(events) == ["impact"]
    prune_visual_events(events, 3)
    assert events == []


def test_pause_freezes_events_because_no_tick_advances() -> None:
    """El podado depende solo de `tick`; renderizar en pausa no lo mueve."""
    from instinct.ui.state import UIState

    event_cls = type(
        derive_visual_events(
            report=_report(3),
            before={1: _creature()},
            after={1: _creature(health=99)},
            messages=[],
        )[0]
    )
    state = UIState()
    state.tick = 3
    state.paused = True
    state.ghosts = [event_cls("impact", tick=3, x=1, y=1, ttl=2)]

    for _ in range(20):
        prune_visual_events(state.ghosts, state.tick)
        assert visual_state(state.ghosts, state.tick, 1, 1, _creature()) == "impact"

    state.tick = 5
    prune_visual_events(state.ghosts, state.tick)
    assert state.ghosts == []
