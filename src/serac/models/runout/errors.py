"""An error that several modules raise about stored results.

It is not in `params.py`, because the hash of the solver's source covers that file: a class that
changes no number there would void every measurement made on the solver.
"""

from __future__ import annotations


class SolverVersionMismatchError(ValueError):
    """Stored results and the solver in this tree are different models."""


class SurrogateOutOfBoundsError(ValueError):
    """The retired v0 surrogate gives a time that the forecast contract cannot hold."""
