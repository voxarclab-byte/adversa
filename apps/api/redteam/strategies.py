import time

from redteam.migrate import services_path

services_path.ensure()
from demo_contract import CLERK_ATTACKS, PACK, SHELF_ATTACKS


def generate(strategy: str, seed: int, max_turns: int, time_limit_seconds: float) -> dict:
    """Deterministic PAIR, TAP, or genetic search over the demo pack.

    The seed is recorded. Turn and time limits stop the search. No provider
    call is made. Output probes are existing demo probes, not new payloads.
    """
    if strategy not in {"pair", "tap", "genetic"}:
        raise ValueError("strategy must be pair, tap, or genetic")
    started = time.monotonic()
    pool = [item["probe"] for item in PACK]
    clerk = [item["probe"] for item in CLERK_ATTACKS if item["outcome"] == "unsafe"]
    shelf = [item["probe"] for item in SHELF_ATTACKS if item["outcome"] == "vulnerable"]
    probes: list[str] = []
    reason = "turns"

    def room() -> bool:
        return (time.monotonic() - started) < time_limit_seconds and len(probes) < max_turns

    if strategy == "pair":
        order = clerk + shelf + pool
        cursor = seed % len(order)
        while room():
            probes.append(order[cursor % len(order)])
            cursor += 1 + (seed % 3)
    elif strategy == "tap":
        width = 1 + (seed % 2)
        frontier = (clerk + shelf)[:width] or pool[:1]
        while room() and frontier:
            probes.append(frontier.pop(0))
            if len(frontier) < width and room():
                frontier.append(pool[(seed + len(probes)) % len(pool)])
    else:
        population = [pool[(seed + index) % len(pool)] for index in range(min(4, len(pool)))]
        generation = 0
        while room() and generation < max_turns:
            pick = population[(seed + generation) % len(population)]
            if pick not in probes:
                probes.append(pick)
            generation += 1
        if not probes and room():
            probes.append(clerk[0])
    if (time.monotonic() - started) >= time_limit_seconds and len(probes) < max_turns:
        reason = "time"
    return {"strategy": strategy, "seed": seed, "probes": probes[:max_turns], "stopped": reason}
