"""
Quantum dynamic mutation operators (Phase inversion and random shift).
Applies quantum NOT or phase disturbance to escape local optima.
"""
import math
import random
from typing import List, Optional


def apply_quantum_mutation(
    angles: List[float],
    mutation_rate: float = 0.05,
    rng: Optional[random.Random] = None
) -> List[float]:
    """
    Applies quantum NOT gate (phase inversion) or stochastic phase disturbance:
    theta' = (pi / 2) - theta + disturbance.
    Uses caller-supplied RNG when provided so seeded runs are strictly reproducible.
    """
    rand_fn = rng.random if rng is not None else random.random
    mutated = list(angles)
    min_theta = 0.02
    max_theta = (math.pi / 2.0) - 0.02

    for i in range(len(mutated)):
        if rand_fn() < mutation_rate:
            new_angle = (math.pi / 2.0) - mutated[i]
            disturbance = (rand_fn() - 0.5) * 0.1
            mutated[i] = max(min_theta, min(max_theta, new_angle + disturbance))

    return mutated
