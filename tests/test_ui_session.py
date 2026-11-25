"""Pruebas de la sesión de la interfaz: carga, colocación, simulación y repetición."""
from __future__ import annotations

from pathlib import Path

import pytest

from instinct.sim.controller import SimulationController
from instinct.sim.engine import TickReport
from instinct.ui.session import Session
from instinct.ui.visual_events import visual_state

GRASS = "terrain Grass\nchar .\nresource_max 100\nregen 2\n"
ROCK = "object Rock\nchar #\nresource_max 100\n"
MAP = "Prueba\n....\n.##.\n....\n"
URUK = """\
creature Uruk
faction isengard
health 80
vision 6
lifespan 400

start:
    wait(1)
    goto start
"""
HUNTER = """\
creature Hunter
faction mordor
health 50
vision 3
lifespan 200

start:
    attack(1, 0, 10)
    goto start
"""


def _waiting_program(name: str, turns: int) -> str:
    """Programa con `wait(n)`: los turnos saltados son los siguientes al primero."""
    return (
        f"creature {name}\nfaction joestar\nhealth 300\nvision 3\nlifespan 400\n\n"
        f"start:\n    wait({turns})\n    goto start\n"
    )


def build_content(tmp_path: Path) -> Path:
    """Crea el directorio base con contenido mínimo cargable."""
    for name, source in (
        ("terrains/grass.te", GRASS),
        ("objects/rock.ob", ROCK),
        ("maps/prueba.map", MAP),
        ("creatures/uruk.ins", URUK),
        ("creatures/hunter.ins", HUNTER),
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(source, encoding="utf-8")
    return tmp_path


def make_session(tmp_path: Path, seed: int = 42) -> Session:
    session = Session(build_content(tmp_path), seed=seed)
    session.load()
    session.select_map("Prueba")
    return session


def test_load_with_maps_enters_selection(tmp_path) -> None:
    session = Session(build_content(tmp_path), seed=42)
    assert session.load() is True
    assert session.state.phase == "map_select"
    assert session.state.map_names == ["Prueba"]


def test_load_without_maps_stays_stuck(tmp_path) -> None:
    base = build_content(tmp_path)
    (base / "maps" / "prueba.map").unlink()
    session = Session(base, seed=42)
    assert session.load() is False
    assert session.state.phase == "no_maps"


def test_load_with_unreadable_file_keeps_valid_content(tmp_path) -> None:
    base = build_content(tmp_path)
    bad_path = base / "creatures" / "z_mal.ins"
    bad_path.write_bytes(b"creature \xf1\n")
    session = Session(base, seed=42)
    assert session.load() is True
    assert session.state.map_names == ["Prueba"]
    assert session.state.loaded is not None
    assert [
        (error.line, error.message, error.path)
        for error in session.state.loaded.load_errors
    ] == [(1, "el archivo no está codificado en UTF-8", str(bad_path))]
    assert "el archivo no está codificado en UTF-8" in session.state.load_report


def test_load_with_duplicate_map_keeps_first_and_reports_second(tmp_path) -> None:
    base = build_content(tmp_path)
    duplicate = base / "maps" / "z_prueba.map"
    duplicate.write_text("Prueba\n....\n....\n....\n", encoding="utf-8")
    session = Session(base, seed=42)
    assert session.load() is True
    assert session.state.map_names == ["Prueba"]
    assert session.state.loaded is not None
    assert session.state.loaded.maps["Prueba"].cells[1][1].object is not None
    assert [
        (error.line, error.message, error.path)
        for error in session.state.loaded.load_errors
    ] == [(1, "nombre de mapa duplicado 'Prueba'", str(duplicate))]
    assert "nombre de mapa duplicado" in session.state.load_report
    assert str(duplicate) in session.state.load_report


def test_select_map_enters_placement(tmp_path) -> None:
    session = make_session(tmp_path)
    assert session.state.phase == "placement"
    assert session.state.world is not None
    assert session.state.engine is not None


def test_select_map_unknown_keeps_phase(tmp_path) -> None:
    session = Session(build_content(tmp_path), seed=42)
    session.load()
    session.select_map("Prueba")
    message = session.select_map("NoExiste")
    assert "no existe" in message
    assert session.state.phase == "placement"
    assert session.state.map_name == "Prueba"


def test_select_map_unknown_with_alternate_wording_keeps_phase(
    tmp_path: Path, monkeypatch
) -> None:
    """Un error con otro redactado no debe preparar la fase de colocación."""
    session = Session(build_content(tmp_path), seed=42)
    session.load()
    original = session._controller.select_map

    def alternate(name: str) -> str:
        return original(name).replace("no existe", "rechazado")

    monkeypatch.setattr(session._controller, "select_map", alternate)

    message = session.select_map("NoExiste")

    assert "rechazado" in message
    assert session.state.phase == "map_select"
    assert session.state.map_name is None
    assert session.state.world is None


def test_pick_species_toggles(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    assert session.state.placement_species == "Uruk"
    session.pick_species("Uruk")
    assert session.state.placement_species is None


def test_cell_places_then_removes(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    assert session.state.world.creature_at(0, 0) is not None
    session.pick_species("Uruk")
    session.cell(0, 0)
    assert session.state.world.creature_at(0, 0) is None
    assert any("retirada" in m for m in session.state.messages)


def test_cell_over_object_reports_occupied(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(1, 1)
    assert session.state.world.creature_at(1, 1) is None
    assert any("ocupada" in m for m in session.state.messages)


def test_cell_records_placement_from_world_not_wording(
    tmp_path: Path, monkeypatch
) -> None:
    """La colocación se registra por el mundo aunque cambie el mensaje."""
    session = make_session(tmp_path)
    original = session._controller.place_creature

    def alternate(species: str, x: int, y: int) -> str:
        return original(species, x, y).replace("colocada", "ubicada")

    monkeypatch.setattr(session._controller, "place_creature", alternate)
    session.pick_species("Uruk")
    session.cell(0, 0)

    assert "ubicada" in session.state.messages[-1]
    assert session.state.world.creature_at(0, 0) is not None
    assert session._placements == [("Uruk", 0, 0)]

    session.cell(1, 1)
    assert session.state.world.creature_at(1, 1) is None
    assert session._placements == [("Uruk", 0, 0)]


def test_cell_without_species_does_nothing(tmp_path) -> None:
    session = make_session(tmp_path)
    session.cell(0, 0)
    assert session.state.messages == []
    assert session.state.world.creature_at(0, 0) is None


def test_start_requires_creatures(tmp_path) -> None:
    session = make_session(tmp_path)
    assert session.start() is False
    assert session.state.phase == "placement"
    assert "coloca al menos una criatura" in session.state.messages[-1]


def test_start_runs_simulation(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    assert session.start() is True
    assert session.state.phase == "simulation"
    assert session.state.paused is False


def test_step_once_advances_tick(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    session.step_once()
    assert session.state.tick == 1


def test_toggle_pause_flips(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    session.toggle_pause()
    assert session.state.paused is True
    session.toggle_pause()
    assert session.state.paused is False


def test_set_speed_ignores_out_of_range(tmp_path) -> None:
    session = make_session(tmp_path)
    session.set_speed(3)
    assert session.state.speed_tps == 10
    session.set_speed(4)
    assert session.state.speed_tps == 30
    session.set_speed(9)
    assert session.state.speed_tps == 30


def test_select_cell_marks_without_editing(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    session.select_cell(2, 2)
    assert session.state.selected_cell == (2, 2)
    assert session.state.world.creature_at(2, 2) is None


def test_reset_returns_to_placement(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    session.step_once()
    session.reset()
    assert session.state.phase == "placement"
    assert list(session.state.world.creatures()) == []
    assert session.state.tick == 0


def test_repeat_seed_replays_same_trace(tmp_path) -> None:
    session = make_session(tmp_path, seed=7)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.pick_species("Hunter")
    session.cell(3, 0)
    session.start()
    for _ in range(3):
        session.step_once()
    first = list(session.state.engine.state().creatures)

    session.state.seed_input = "7"
    session.repeat_seed()
    assert session.state.phase == "simulation"
    assert session.state.world.creature_at(0, 0) is not None
    assert session.state.world.creature_at(3, 0) is not None
    for _ in range(3):
        session.step_once()
    second = list(session.state.engine.state().creatures)
    assert first == second


def test_repeat_seed_changes_seed_value(tmp_path) -> None:
    session = make_session(tmp_path, seed=7)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    session.state.seed_input = "99"
    session.repeat_seed()
    assert session.state.seed == 99
    assert session.state.world.creature_at(0, 0) is not None


def test_repeat_seed_unknown_map_with_alternate_wording_keeps_state(
    tmp_path: Path, monkeypatch
) -> None:
    """Un error con otro redactado no sustituye la fachada, el mundo ni la fase."""
    session = make_session(tmp_path, seed=7)
    session.state.map_name = "NoExiste"
    session.state.seed_input = "99"
    previous_controller = session._controller
    previous_world = session.state.world
    previous_phase = session.state.phase

    original = SimulationController.select_map

    def alternate(self, name: str) -> str:
        return original(self, name).replace("no existe", "rechazado")

    monkeypatch.setattr(SimulationController, "select_map", alternate)

    session.repeat_seed()

    assert any("rechazado" in message for message in session.state.messages)
    assert session._controller is previous_controller
    assert session.state.world is previous_world
    assert session.state.seed == 7
    assert session.state.seed_input == "99"
    assert session.state.phase == previous_phase


def test_repeat_seed_with_garbage_input_keeps_seed(tmp_path) -> None:
    session = make_session(tmp_path, seed=7)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    session.state.seed_input = "siete"
    session.repeat_seed()
    assert session.state.seed == 7


def test_events_appear_live_two_ticks_and_disappear(tmp_path) -> None:
    """S3.6: el desgaste basal genera `hurt` que caduca por tick, no por reloj."""
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()

    session.step_once()
    first = [event.tick for event in session.state.ghosts]
    assert first and set(first) == {1}

    session.step_once()
    assert 1 in [event.tick for event in session.state.ghosts]
    assert 2 in [event.tick for event in session.state.ghosts]

    session.step_once()
    remaining = [event.tick for event in session.state.ghosts]
    assert 1 not in remaining
    assert 3 in remaining


def test_step_once_consumes_the_tick_report(tmp_path, monkeypatch) -> None:
    """S3.2: el TickReport devuelto por engine.step llega al adaptador."""
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()

    original = session.state.engine.step

    def stepped() -> TickReport:
        report = original()
        return TickReport(
            tick=report.tick + 50,
            deaths=report.deaths,
            births=report.births,
            order=report.order,
        )

    monkeypatch.setattr(session.state.engine, "step", stepped)
    session.step_once()

    assert session.state.tick == session.state.engine.tick
    assert session.state.ghosts
    assert all(event.tick == session.state.engine.tick + 50 for event in session.state.ghosts)


def test_pause_does_not_advance_event_lifecycle(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    session.step_once()
    snapshot = list(session.state.ghosts)

    session.toggle_pause()
    assert session.state.paused is True
    for _ in range(10):
        session.state.engine.step()
    assert session.state.ghosts == snapshot
    assert session.state.tick == 1


def test_reset_and_repeat_clear_ghosts(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    session.step_once()
    assert session.state.ghosts

    session.reset()
    assert session.state.ghosts == []

    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    session.step_once()
    session.state.seed_input = "42"
    session.repeat_seed()
    assert session.state.ghosts == []


def test_pull_logs_returns_only_the_new_messages(tmp_path) -> None:
    session = make_session(tmp_path)
    session.pick_species("Uruk")
    session.cell(0, 0)
    session.start()
    assert session._pull_logs() == []
    session._controller.logs.append("Uruk ruge: menacing")
    assert session._pull_logs() == ["Uruk ruge: menacing"]
    assert session._pull_logs() == []


@pytest.mark.parametrize(("turns", "skipped"), ((2, (2,)), (3, (2, 3))))
def test_wait_state_is_visible_on_skipped_turns(
    tmp_path, turns: int, skipped: tuple[int, ...]
) -> None:
    """BLOQUEANTE: `wait_remaining` se decrementa dentro de `engine.step()`.

    La señal debe capturarse antes del paso; en el turno saltado el valor
    leído después del step ya es 0 (o uno menos), así que mirarlo solo
    después hacía inalcanzable el estado `wait` en simulación real.
    """
    base = build_content(tmp_path)
    (base / "creatures" / "waiter.ins").write_text(
        _waiting_program("Waiter", turns), encoding="utf-8"
    )
    session = Session(base, seed=42)
    session.load()
    session.select_map("Prueba")
    session.pick_species("Waiter")
    session.cell(0, 0)
    session.start()

    observed = {}
    for _ in range(max(skipped) + 1):
        wait_before = session.state.world.creature_at(0, 0).wait_remaining
        session.step_once()
        creature = session.state.world.creature_at(0, 0)
        observed[session.state.tick] = (
            wait_before,
            creature.wait_remaining,
            visual_state(session.state.ghosts, session.state.tick, 0, 0, creature),
        )

    for tick in skipped:
        wait_before, wait_after, state = observed[tick]
        assert wait_before > 0 and wait_after < wait_before
        assert state == "wait"
