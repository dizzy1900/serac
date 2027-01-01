"""The gate on the older v0 commands, which run today's solver on a bed that is refused (gap 256).

The v0 ensemble is retired (ADR-0019), and the corridor bed these commands build does not meet
launch condition L11. They are kept so that old evidence can be looked into. So each of them
refuses unless the caller passes `FLAG`, says `NOTICE` before it starts, and writes it into what it
writes. The flag accepts no bed and meets no launch condition: it only shows that the caller knows
what the output is.
"""

from __future__ import annotations

import sys

FLAG = "--run-retired-ensemble-on-refused-bed"

NOTICE = (
    "NOT A FORECAST. This belongs to the retired v0 runout ensemble (ADR-0019). On the Langtang "
    "corridor it uses a bed that is refused: it fails launch condition L11, with false walls and "
    "basins (RELEASE_STATUS gap 83). No number from it may be given to anybody who could act on "
    "it, or be taken for a run on an accepted bed."
)

_RULE = "=" * 78


class RetiredRunRefusedError(RuntimeError):
    """A retired v0 command was called without `FLAG`."""


def require_retired_run(accepted: bool) -> None:
    """Refuse without the flag. With it, say `NOTICE` on standard error before anything runs."""
    if not accepted:
        raise RetiredRunRefusedError(f"refused: {NOTICE} To run it all the same, pass {FLAG}.")
    sys.stderr.write(f"{_RULE}\n{NOTICE}\n{_RULE}\n")
    sys.stderr.flush()
