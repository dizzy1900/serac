"""M3 — slope watch: the kinematic anomaly layer.

serac's L0/L1 layer. It ranks slope units by destabilisation evidence from InSAR and optical
feature tracking and assigns each an ordinal watch tier (Quiet / Elevated / Watch).

**It never outputs a failure date and never outputs a calibrated failure probability.** With
one positive event in the archive no ROC is claimable and no probability is estimable; the
tier is an ordinal ranking whose thresholds were pre-registered before any backtest ran
(`reports/watch/PREREGISTRATION.md`). See `reports/MODEL_CARD_watch.md`.

Scoring is behind `serac.ports.watch.WatchAnomalyModel`. v0 (`RobustZWatch`) wraps the
pre-registered robust-z functions. v1 (`CubeAutoencoderWatch`) is the feature-cube
autoencoder interface; no model has been trained in this repository. The backtest still
calls `anomaly.walk_forward` directly and is not remounted on the port.
"""

from __future__ import annotations

from pathlib import Path
from typing import Final

ANALYSIS: Final[str] = "v2"
"""Subdirectory every report and derived raster is written to.

The v1 reports sit directly in `reports/watch/`. They came from defective code, their outcomes
are known, and they are kept as evidence, so the pipeline has no way to write there."""


def watch_reports_dir(reports_dir: Path) -> Path:
    return reports_dir / "watch" / ANALYSIS


def watch_interim_dir(data_dir: Path) -> Path:
    """MintPy work, its inputs and the network plan. Track-independent inputs (burst listings,
    slope units, glacier outlines) stay in the parent, because v1 and v2 share them."""
    return data_dir / "interim" / "watch" / ANALYSIS


WATCH_VERSION = "0.2.0"
