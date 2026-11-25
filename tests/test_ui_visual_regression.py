"""Regresión visual: determinismo por semilla y estado fresco/agotado de objetos."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
pytest.importorskip("pygame")

import pygame  # noqa: E402

from instinct.loaders.creature_loader import load_creature  # noqa: E402
from instinct.ui.assets import Assets  # noqa: E402
from instinct.ui.constants import (  # noqa: E402
    COLORS,
    FACTION_COLORS,
    HEALTH_BAR_BOTTOM_MARGIN,
    HEALTH_BAR_HEIGHT,
    HEALTH_BAR_INSET,
)
from instinct.ui.creature_art import family_for, family_map  # noqa: E402
from instinct.ui.state import UIState, VisualEvent  # noqa: E402
from instinct.ui.terrain_variants import stable_variant  # noqa: E402
from instinct.ui.view import View  # noqa: E402
from instinct.ui.visual_events import visual_state  # noqa: E402
from instinct.world.entities import Creature, Terrain, WorldObject  # noqa: E402
from instinct.world.world import World  # noqa: E402


@pytest.fixture(autouse=True)
def _pygame_ready():
    pygame.init()
    yield
    pygame.quit()


def capture(state: UIState, size: tuple[int, int] = (640, 400)) -> tuple[pygame.Surface, View]:
    """Renderiza el estado en una superficie offscreen y devuelve (screen, view)."""
    screen = pygame.Surface(size)
    view = View(Assets())
    view.render(screen, state)
    return screen, view


def capture_token(faction: str, name: str, tile_size: int) -> pygame.Surface:
    """Captura offscreen una ficha de especie sin inicial ni fuentes del sistema."""
    surface = pygame.Surface((tile_size, tile_size), pygame.SRCALPHA)
    surface.blit(Assets(tile_size).creature_token(faction, name), (0, 0))
    return surface


def _world_with_creature(name: str, faction: str) -> World:
    source = (
        f"creature {name}\nfaction {faction}\nhealth 100\nvision 3\nlifespan 200\n\n"
        "start:\n    wait(1)\n    goto start\n"
    )
    program = load_creature(source).creature
    assert program is not None
    world = World(4, 3, Terrain("Grass", ".", 100, 2))
    assert world.place_creature(1, 1, Creature(program))
    return world


def _world_with_objects(*, reserve: int = 100, resource_max: int = 100) -> World:
    terrain = Terrain("Grass", ".", 100, 2)
    world = World(20, 12, terrain)
    rock = WorldObject("Rock", "#", resource_max)
    world.place_object(3, 3, rock)
    placed = world.object_at(3, 3)
    assert placed is not None
    placed.reserve = reserve
    return world


def _state_with_world(world: World, *, seed: int = 42, tick: int = 0, tile_size: int = 32) -> UIState:
    state = UIState()
    state.phase = "simulation"
    state.world = world
    state.seed = seed
    state.tick = tick
    state.tile_size = tile_size
    state.camera_x = 0
    state.camera_y = 0
    return state


# ---------------------------------------------------------------------------
# stable_variant
# ---------------------------------------------------------------------------


def test_stable_variant_range() -> None:
    for seed in (0, 42, 9_999_999_999):
        for x in range(20):
            for y in range(12):
                value = stable_variant(seed, x, y, "Grass")
                assert 0 <= value <= 3


def test_stable_variant_differs_from_checkerboard() -> None:
    # En una rejilla >=20x12, al menos una celda debe diferir de (x+y)%4.
    differs = any(
        stable_variant(42, x, y, "Grass") != (x + y) % 4
        for y in range(12)
        for x in range(20)
    )
    assert differs


def test_stable_variant_is_deterministic() -> None:
    assert stable_variant(42, 5, 7, "Morioh") == stable_variant(42, 5, 7, "Morioh")
    assert stable_variant(42, 5, 7, "Morioh") == stable_variant(42, 5, 7, "morioh")
    assert stable_variant(42, 5, 7, None) == stable_variant(42, 5, 7, None)


def test_stable_variant_changes_with_inputs() -> None:
    base = stable_variant(42, 1, 2, "Grass")
    changed = any(
        stable_variant(seed, x, y, name) != base
        for seed, x, y, name in (
            (43, 1, 2, "Grass"),
            (42, 2, 2, "Grass"),
            (42, 1, 3, "Grass"),
            (42, 1, 2, "Adoquin"),
        )
    )
    assert changed


def test_stable_variant_cross_process_hashseed() -> None:
    code = (
        "from instinct.ui.terrain_variants import stable_variant;"
        "print(stable_variant(42, 3, 4, 'Grass'))"
    )
    results = []
    for hashseed in ("0", "12345"):
        env = os.environ.copy()
        env["PYTHONHASHSEED"] = hashseed
        env.setdefault("SDL_VIDEODRIVER", "dummy")
        env.setdefault("SDL_AUDIODRIVER", "dummy")
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).resolve().parents[1]),
            env=env,
            check=True,
        )
        results.append(proc.stdout.strip())
    assert len(set(results)) == 1
    assert results[0] in {"0", "1", "2", "3"}


# ---------------------------------------------------------------------------
# Determinismo de render
# ---------------------------------------------------------------------------


def test_render_deterministic_same_seed_tick_zoom() -> None:
    world_a = _world_with_objects()
    world_b = _world_with_objects()
    state_a = _state_with_world(world_a, seed=42, tick=0, tile_size=32)
    state_b = _state_with_world(world_b, seed=42, tick=0, tile_size=32)
    screen_a, _ = capture(state_a)
    screen_b, _ = capture(state_b)
    assert pygame.image.tostring(screen_a, "RGBA") == pygame.image.tostring(screen_b, "RGBA")


def test_render_differs_when_seed_changes() -> None:
    terrain = Terrain("Grass", ".", 100, 2)
    world_a = World(20, 12, terrain)
    world_b = World(20, 12, terrain)
    state_a = _state_with_world(world_a, seed=1, tick=0, tile_size=32)
    state_b = _state_with_world(world_b, seed=9999, tick=0, tile_size=32)
    screen_a, _ = capture(state_a)
    screen_b, _ = capture(state_b)
    assert pygame.image.tostring(screen_a, "RGBA") != pygame.image.tostring(screen_b, "RGBA")


# ---------------------------------------------------------------------------
# Estado fresco/agotado de objetos
# ---------------------------------------------------------------------------


def test_depleted_object_renders_differently() -> None:
    fresh_world = _world_with_objects(reserve=100, resource_max=100)
    depleted_world = _world_with_objects(reserve=10, resource_max=100)  # 10% < 25%
    fresh_state = _state_with_world(fresh_world)
    depleted_state = _state_with_world(depleted_world)
    fresh_screen, _ = capture(fresh_state)
    depleted_screen, _ = capture(depleted_state)
    assert pygame.image.tostring(fresh_screen, "RGBA") != pygame.image.tostring(
        depleted_screen, "RGBA"
    )


def test_object_display_color_depleted() -> None:
    assets = Assets()
    fresh = assets.object_display_color("Rock", reserve=100, resource_max=100)
    depleted = assets.object_display_color("Rock", reserve=10, resource_max=100)
    borderline = assets.object_display_color("Rock", reserve=25, resource_max=100)
    assert fresh != depleted
    # 25% no está agotado (<25% es el umbral)
    assert borderline == fresh


def test_minimap_uses_same_object_display_color() -> None:
    assets = Assets()
    terrain = SimpleNamespace(name="Grass")
    depleted_obj = SimpleNamespace(name="Rock", reserve=10, resource_max=100)
    game_map = SimpleNamespace(
        width=1,
        height=1,
        cells=[[SimpleNamespace(terrain=terrain, object=depleted_obj)]],
    )
    state = UIState()
    state.loaded = SimpleNamespace(maps={"M": game_map})
    view = View(assets)
    preview = view._map_preview(state, "M")
    expected = assets.object_display_color("Rock", reserve=10, resource_max=100)
    assert preview.get_at((0, 0))[:3] == expected


# ---------------------------------------------------------------------------
# Siluetas por especie (S2)
# ---------------------------------------------------------------------------


JJO_SPECIES = ("Jotaro", "Joseph", "Kakyoin", "Polnareff", "Dio")


def test_family_lookup_is_case_insensitive_and_falls_back_to_generic() -> None:
    for name, family in zip(
        JJO_SPECIES, ("jotaro", "joseph", "kakyoin", "polnareff", "dio")
    ):
        assert family_for(name) == family
        assert family_for(name.upper()) == family
        assert family_for(name.swapcase()) == family
    for unknown in ("Uruk", "Hunter", "Hobbit", "Ent", "Dwarf", "", None, "Ñandú 42"):
        assert family_for(unknown) == "_generic"


def test_family_map_survives_case_collisions() -> None:
    mapping = family_map(["Jotaro", "jotaro", "JOTARO", "Uruk", "URUK"])
    assert mapping["jotaro"] == "jotaro"
    assert mapping["uruk"] == "_generic"


@pytest.mark.parametrize("tile_size", (16, 32, 64))
def test_five_jojo_silhouettes_are_distinct_without_initials(tile_size: int) -> None:
    tokens = [capture_token("joestar", name, tile_size) for name in JJO_SPECIES]
    encoded = {pygame.image.tostring(token, "RGBA") for token in tokens}
    assert len(encoded) == len(JJO_SPECIES)
    assert all(token.get_at((0, 0)).a == 0 for token in tokens)


def test_silhouette_scales_in_uniform_logical_blocks() -> None:
    small = capture_token("joestar", "Jotaro", 16)
    big = capture_token("joestar", "Jotaro", 64)
    for y in range(16):
        for x in range(16):
            color = small.get_at((x, y))
            for dy in range(4):
                for dx in range(4):
                    assert big.get_at((x * 4 + dx, y * 4 + dy)) == color


def test_unknown_and_renamed_names_share_the_generic_fallback() -> None:
    assets = Assets(tile_size=32)
    uruk = assets.creature_token("isengard", "Uruk")
    renamed = assets.creature_token("isengard", "Orc")
    assert pygame.image.tostring(uruk, "RGBA") == pygame.image.tostring(renamed, "RGBA")
    assert pygame.image.tostring(uruk, "RGBA") != pygame.image.tostring(
        assets.creature_token("isengard", "Jotaro"), "RGBA"
    )


def test_render_at_16px_keeps_outline_and_faction_accent() -> None:
    state = _state_with_world(_world_with_creature("Jotaro", "joestar"), tile_size=16)
    screen, _ = capture(state)
    # La criatura está en (1, 1), así que su celda ocupa (16, 16)-(31, 31).
    pixels = {
        screen.get_at((x, y))[:3] for y in range(16, 32) for x in range(16, 32)
    }
    accent = FACTION_COLORS["joestar"]
    outline = tuple(max(0, channel - 80) for channel in accent)
    assert accent in pixels
    assert outline in pixels


# ---------------------------------------------------------------------------
# Estados por criatura y pips de veteranía (S3.4-S3.6)
# ---------------------------------------------------------------------------


VISUAL_STATES = (
    "idle",
    "wait",
    "impact",
    "reproduce",
    "roar",
    "hurt",
    "ictus",
    "death",
)


def _state_token(visual_state: str, frame: int, tile_size: int = 16) -> pygame.Surface:
    surface = pygame.Surface((tile_size, tile_size), pygame.SRCALPHA)
    surface.blit(
        Assets(tile_size).creature_token(
            "joestar", "Jotaro", state=visual_state, frame=frame
        ),
        (0, 0),
    )
    return surface


@pytest.mark.parametrize("visual_state", VISUAL_STATES)
def test_each_visual_state_has_two_distinct_frames_from_tick(visual_state: str) -> None:
    """S3.4: dos frames por estado, ambos distintos y sin reloj real."""
    first = _state_token(visual_state, 0)
    second = _state_token(visual_state, 1)
    assert pygame.image.tostring(first, "RGBA") != pygame.image.tostring(second, "RGBA")
    assert pygame.image.tostring(first, "RGBA") != pygame.image.tostring(
        _state_token("alive", 0), "RGBA"
    )


def test_ictus_is_a_cross_while_impact_is_an_arc() -> None:
    """El ictus se distingue por forma, no solo por color."""
    fill = FACTION_COLORS["joestar"]
    shine = tuple(min(255, channel + 55) for channel in fill)
    cross = _state_token("ictus", 0)
    arc = _state_token("impact", 0)
    assert all(cross.get_at((8, y))[:3] == shine for y in range(1, 15))
    assert not all(arc.get_at((8, y))[:3] == shine for y in range(1, 15))
    arc_pixels = {
        (x, y)
        for y in range(16)
        for x in range(16)
        if arc.get_at((x, y))[:3] == shine
    }
    assert any(x >= 9 and y <= 10 for x, y in arc_pixels)


@pytest.mark.parametrize(
    "visual_state", ("wait", "reproduce", "roar", "hurt", "death")
)
def test_action_states_are_visually_distinct_from_idle(visual_state: str) -> None:
    idle = pygame.image.tostring(_state_token("idle", 0), "RGBA")
    assert pygame.image.tostring(_state_token(visual_state, 0), "RGBA") != idle


@pytest.mark.parametrize(
    ("age", "expected"),
    ((0, 0), (49, 0), (50, 1), (100, 1), (150, 1), (151, 2), (200, 2)),
)
def test_veterancy_pip_thresholds(age: int, expected: int) -> None:
    """S3.5: <25% -> 0, 25-75% -> 1, >75% -> 2."""
    view = View(Assets())
    assert view._veterancy_pips(age, 200) == expected


def test_veterancy_pips_are_shapes_without_text(monkeypatch) -> None:
    """Gate B: ni una sola etiqueta de nivel/veteranía."""
    view = View(Assets())

    def no_font(*args, **kwargs):
        raise AssertionError("los pips no deben renderizar texto")

    monkeypatch.setattr(view.assets, "font_ui", SimpleNamespace(render=no_font))
    screen = pygame.Surface((32, 32))
    view._draw_veterancy_pips(screen, pygame.Rect(0, 0, 32, 32), 2)
    assert screen.get_at((28, 2))[:3] == COLORS["warning"]
    assert screen.get_at((24, 2))[:3] == COLORS["warning"]


def test_living_newborn_is_not_painted_as_the_dead_victim() -> None:
    """Una cría viva en la casilla del muerto no hereda su tumba ni sus pips."""
    state = _state_with_world(_world_with_creature("Cria", "joestar"), tick=1)
    state.ghosts = [
        VisualEvent(
            "death", tick=1, x=1, y=1, ttl=2,
            name="Victima", faction="dio", age=190, lifespan=200,
        ),
        VisualEvent(
            "spark", tick=1, x=1, y=1, ttl=2,
            name="Cria", faction="joestar", age=0, lifespan=200,
        ),
    ]
    creature = state.world.creature_at(1, 1)
    assert creature is not None
    assert visual_state(state.ghosts, state.tick, 1, 1, creature) == "reproduce"

    screen, _ = capture(state)
    pixels = {screen.get_at((x, y))[:3] for y in range(32, 64) for x in range(32, 64)}
    assert FACTION_COLORS["joestar"] in pixels
    assert FACTION_COLORS["dio"] not in pixels
    assert COLORS["warning"] not in pixels  # los 2 pips de la víctima no aparecen


def test_health_bar_is_unchanged_when_a_visual_event_is_active() -> None:
    state = _state_with_world(_world_with_creature("Jotaro", "joestar"), tile_size=32)
    plain, _ = capture(state)
    state.ghosts = [VisualEvent("hurt", tick=0, x=1, y=1, ttl=2)]
    marked, _ = capture(state)

    tile = 32
    bar = (
        1 * tile + HEALTH_BAR_INSET,
        2 * tile + tile - HEALTH_BAR_HEIGHT - HEALTH_BAR_BOTTOM_MARGIN,
        tile - HEALTH_BAR_INSET * 2,
        HEALTH_BAR_HEIGHT,
    )
    before = pygame.image.tostring(plain.subsurface(pygame.Rect(bar)), "RGBA")
    after = pygame.image.tostring(marked.subsurface(pygame.Rect(bar)), "RGBA")
    assert before == after


def test_offscreen_capture_is_stable_while_paused_and_at_30tps() -> None:
    """S3.6: pausa y speed_tps=30 renderizan sin reloj ni ventana."""
    state = _state_with_world(_world_with_creature("Jotaro", "joestar"), tile_size=32)
    state.paused = True
    state.speed_index = 4
    assert state.speed_tps == 30
    state.ghosts = [VisualEvent("roar", tick=state.tick, x=1, y=1, ttl=2)]

    first, _ = capture(state)
    second, _ = capture(state)
    assert first.get_size() == (640, 400)
    assert pygame.image.tostring(first, "RGBA") == pygame.image.tostring(second, "RGBA")
    assert len(state.ghosts) == 1  # el render no poda ni en pausa ni a 30 tps
