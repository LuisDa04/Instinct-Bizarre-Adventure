"""Estado observable de la interfaz: lo único que el render lee en cada frame."""
from __future__ import annotations

from dataclasses import dataclass, field

from instinct.loaders.pipeline import LoadedWorld
from instinct.sim.engine import Engine
from instinct.world.world import World

from instinct.sim.controller import SimulationController

from .constants import (
    BASE_TILE_SIZE,
    PHASE_NO_MAPS,
    PHASE_SIMULATION,
)


@dataclass(frozen=True)
class VisualEvent:
    """Cue visual efímero, fechado por tick y nunca por reloj real.

    ``kind`` es el estado de dibujo que produce (`impact`, `hurt`, `spark`,
    `roar`, `ictus`, `death`). ``ttl`` cuenta ticks de vida: aparece en
    ``tick`` y desaparece cuando ``state.tick - tick >= ttl``. Se guarda la
    referencia de especie/facción y la veteranía final porque el motor
    retira al muerto del mundo sin limpiar su objeto.

    ``creature_ref`` es la referencia viva del sujeto del cue (identidad por
    objeto, nunca por ``id()``: Python puede reutilizar ese entero). No
    participa en la igualdad ni en el ``repr``: el render la usa para no
    atribuir a una criatura los cues retenidos de otra, y los tests siguen
    comparando eventos por sus campos visibles.

    Puerta C: el impacto es compartido. `attack` y `consume` no escriben
    log y solo se manifiestan como pérdida extra de salud, así que este
    evento no distingue entre ellos ni identifica al agresor.
    """

    kind: str
    tick: int
    x: int
    y: int
    ttl: int = 2
    name: str = ""
    faction: str = ""
    age: int = 0
    lifespan: int = 0
    creature_ref: object | None = field(
        default=None, compare=False, repr=False
    )


@dataclass
class UIState:
    """Reúne lo lógico (fase, mundo, mensajes) y lo visual (cámara, hover).

    La sesión muta la parte lógica y los controles la visual; la vista
    solo lee. Vive en un solo objeto para que render y entrada nunca
    desincronicen.
    """

    # Fase actual de la aplicación
    phase: str = PHASE_NO_MAPS

    # Carga
    loaded: LoadedWorld | None = None
    load_report: str = ""

    # Mapa elegido y mundo/motor que montó la fachada
    map_name: str | None = None
    world: World | None = None
    engine: Engine | None = None

    # Colocación
    placement_species: str | None = None
    selected_cell: tuple[int, int] | None = None

    # Simulación
    paused: bool = False
    speed_index: int = 0
    tick: int = 0
    seed: int = 42
    seed_input: str = "42"
    seed_focused: bool = False

    # Registro de la sesión: mensajes de colocación y del motor
    messages: list[str] = field(default_factory=list)

    # Cues visuales efímeros derivados del último tick (S3)
    ghosts: list[VisualEvent] = field(default_factory=list)

    # Cámara y rejilla
    camera_x: int = 0
    camera_y: int = 0
    tile_size: int = BASE_TILE_SIZE
    hover_cell: tuple[int, int] | None = None

    @property
    def speed_tps(self) -> float:
        """Ticks por segundo de la velocidad seleccionada."""
        return SimulationController.SPEEDS[self.speed_index]

    @property
    def map_names(self) -> list[str]:
        """Nombres de los mapas válidos cargados."""
        if self.loaded is None:
            return []
        return list(self.loaded.maps)

    @property
    def species_names(self) -> list[str]:
        """Nombres de las criaturas válidas cargadas."""
        if self.loaded is None:
            return []
        return list(self.loaded.creatures)

    def in_simulation(self) -> bool:
        """Indica si la simulación está corriendo (en marcha o en pausa)."""
        return self.phase == PHASE_SIMULATION
