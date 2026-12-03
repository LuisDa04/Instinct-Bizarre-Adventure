"""Adaptador UI-only entre un tick del motor y los cues visuales de la rejilla.

No toca el motor ni el intérprete: solo combina el ``TickReport``, un diff
de referencias por ``id()`` y los mensajes nuevos del registro. Todo se fecha
con ``report.tick``; nunca se consulta el reloj.

Colisiones documentadas de la Puerta C:

* ``attack`` y ``consume`` comparten ``strike()`` y no escriben log. Su
  efecto observable es una pérdida de salud mayor que el desgaste basal
  de 1 por tick, pero ``reproduce`` también paga vida al crear una cría.
  Por eso se emite un único cue ``impact`` (compartido) y no se promete
  distinguir el origen ni identificar al agresor.
* Solo los errores que incluyen ``línea`` (``ExecutionError``) marcan
  ictus. Un ``RuntimeError`` se queda en cue ``death`` normal.
* Riesgo residual: la detección de impacto mira la pérdida **neta** de
  salud mayor que 1. Un ``consume`` con ``heal >= damage`` puede no
  mostrar ningún cue aunque haya golpeado.
* Los mensajes de ``roar`` e ``interpreter`` no llevan id de criatura.
  Con dos homónimos el cue se atribuye a la **primera** coincidencia por
  ``casefold`` (índice de la sesión). Una atribución exacta exigiría
  cambiar el intérprete o el motor para publicar el id, fuera de alcance.
"""
from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from instinct.sim.engine import TickReport

from .state import VisualEvent

# Orden de dibujo cuando varios cues caen en la misma casilla. La espera
# gana al desgaste basal (`hurt`) para que el turno saltado se lea como
# espera aunque el motor ya haya cobrado el punto de vida del tick.
_PRIORITY = {
    "ictus": 7,
    "death": 6,
    "impact": 5,
    "spark": 4,
    "roar": 3,
    "wait": 2,
    "hurt": 0,
}

# `spark` (nacimiento) se dibuja como estado de reproducción; el resto
# comparte nombre con el estado visual.
_DRAW_STATE = {"spark": "reproduce"}

# Marcas que siguen teniendo sentido en una casilla vacía: la tumba y el
# ictus se dibujan sobre el suelo porque ya no hay criatura que las porte.
_TOMB_KINDS = frozenset({"death", "ictus"})


def _cue(
    kind: str, tick: int, creature: Any, ttl: int = 2
) -> VisualEvent:
    """Construye un evento con la identidad y veteranía de la criatura."""
    return VisualEvent(
        kind=kind,
        tick=tick,
        x=creature.x,
        y=creature.y,
        ttl=ttl,
        name=creature.name,
        faction=creature.faction,
        age=creature.age,
        lifespan=creature.lifespan,
        creature_ref=creature,
    )


def _find_creature(name: str, pools: Iterable[dict[int, Any]]) -> Any | None:
    """Localiza por nombre, primero entre los vivos al inicio del tick."""
    for pool in pools:
        for creature in pool.values():
            if creature.name.casefold() == name.casefold():
                return creature
    return None


def derive_visual_events(
    *,
    report: TickReport,
    before: dict[int, Any],
    after: dict[int, Any],
    messages: list[str],
    health_before: dict[int, int] | None = None,
    waiting_before: set[int] | None = None,
) -> list[VisualEvent]:
    """Deriva los cues de un tick sin mutar criaturas ni el motor.

    Args:
        report: Resumen devuelto por ``Engine.step()``; su ``tick`` fecha
            todos los eventos y sus contadores se usan como comprobación
            de que el paso fue consumido por la fachada.
        before: Referencias por ``id()`` de las criaturas previas al paso.
        after: Referencias por ``id()`` de las criaturas tras el paso.
        messages: Líneas nuevas del registro (no el historial completo).
        health_before: Salud copiada antes del paso. La sesión la necesita
            porque las referencias de `before` se mutan en sitio durante
            `engine.step()`; sin esta copia el delta siempre sería cero.
        waiting_before: Ids con ``wait_remaining > 0`` antes del paso. El
            motor lo decrementa al empezar el turno saltado, así que el
            valor leído después ya no sirve para marcar ese tick.
    """
    tick = report.tick
    events: list[VisualEvent] = []

    # Muertes: el motor retira del mundo pero no limpia la referencia que
    # guardamos en `before`, así que conservamos su (x, y) y veteranía final.
    for identifier, creature in before.items():
        if identifier not in after and report.deaths:
            events.append(_cue("death", tick, creature))

    # Nacimientos: consumo de `report.births` y diff de referencias.
    if report.births:
        for identifier, creature in after.items():
            if identifier not in before:
                events.append(_cue("spark", tick, creature))

    for message in messages:
        head, separator, _ = message.partition(":")
        if not separator:
            continue
        if " ruge:" in message:
            speaker = _find_creature(
                message.split(" ruge:", 1)[0].strip(), (before, after)
            )
            if speaker is not None:
                events.append(_cue("roar", tick, speaker))
        elif "línea" in message and not head.endswith(" dice"):
            # `ExecutionError.__str__` incluye `línea N:`; RuntimeError no.
            speaker = _find_creature(head.strip(), (before, after))
            if speaker is not None:
                events.append(_cue("ictus", tick, speaker))

    # Salud: -1 es el desgaste normal; cualquier caída mayor es el cue
    # compartido de impacto (attack/consume/reproduce, ver módulo).
    for identifier, creature in after.items():
        previous = before.get(identifier)
        if previous is None:
            continue
        old_health = (
            health_before.get(identifier, previous.health)
            if health_before is not None
            else previous.health
        )
        drop = old_health - creature.health
        if drop > 1:
            events.append(_cue("impact", tick, creature))
        elif drop > 0:
            events.append(_cue("hurt", tick, creature))

    # Espera: señal del tick, no estado persistente (ttl=1). Se capturó
    # antes del paso porque engine.step() ya la consumió al saltar el turno.
    if waiting_before:
        for identifier, creature in after.items():
            if identifier in waiting_before:
                events.append(_cue("wait", tick, creature, ttl=1))

    return events


def prune_visual_events(events: list[VisualEvent], tick: int) -> None:
    """Elimina en sitio los cues caducados por diferencia de ticks."""
    events[:] = [event for event in events if 0 <= tick - event.tick < event.ttl]


def active_events(
    events: Iterable[VisualEvent], tick: int, x: int, y: int
) -> list[VisualEvent]:
    """Devuelve los cues vigentes en una casilla, sin podar la lista."""
    return [
        event
        for event in events
        if event.x == x
        and event.y == y
        and 0 <= tick - event.tick < event.ttl
    ]


def strongest_event(
    events: Iterable[VisualEvent],
    tick: int,
    x: int,
    y: int,
    creature: Any | None = None,
) -> VisualEvent | None:
    """Devuelve el cue dominante de la casilla o None si no hay ninguno.

    La casilla y el sujeto del cue deben coincidir. Con una criatura viva
    solo cuentan los cues que la referencian por identidad: si en el tick
    anterior la casilla era de otra criatura (o de la misma antes de
    moverse), su cue retenido no puede describir a la de ahora. En una
    casilla vacía solo quedan `death` e `ictus`, las marcas legítimas del
    suelo; `hurt`, `impact`, `wait`, `roar` y `spark` de una criatura que
    ya se fue dejan de pintarse y no generan copia fantasma.
    """
    candidates = active_events(events, tick, x, y)
    if creature is not None:
        candidates = [
            event for event in candidates if event.creature_ref is creature
        ]
    else:
        candidates = [
            event for event in candidates if event.kind in _TOMB_KINDS
        ]
    if not candidates:
        return None
    return max(candidates, key=lambda event: _PRIORITY.get(event.kind, -1))


def visual_state(
    events: Iterable[VisualEvent], tick: int, x: int, y: int, creature: Any | None
) -> str:
    """Resuelve el estado de dibujo de una casilla.

    Ictus, muerte, impacto, reproducción, rugido y espera ganan al
    desgaste basal (`hurt`). La espera llega como cue de un solo tick
    capturado antes del step, o como respaldo del valor post-step.
    """
    dominant = strongest_event(events, tick, x, y, creature)
    if dominant is not None and _PRIORITY.get(dominant.kind, -1) >= 1:
        return _DRAW_STATE.get(dominant.kind, dominant.kind)
    if creature is not None and getattr(creature, "wait_remaining", 0) > 0:
        return "wait"
    if dominant is not None:
        return dominant.kind
    return "idle"
