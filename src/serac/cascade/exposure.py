"""Turn an AOI's committed exposure layer into the `ExposureItem` list the contract wants.

`ExposureItem` is deliberately thin -- id, type, transect, replacement value, population --
so the loss layer never sees geometry it might be tempted to reason about. Everything the
engine needs beyond that (installed capacity, in particular) travels separately in
`ExposureBundle.capacities`, keyed by asset id, because the published contract has no field
for it and adding one is not this component's decision to make.

A sourced replacement value in the asset record is passed on in its own currency and price year.
An asset whose record says that a search found none (`replacement_value_note`) is left out of
`capacities`, so that no value is derived for it: a recorded null beats an estimate.

What the AOI does not carry, measured rather than assumed, is in `ExposureBundle.gaps`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from serac.domain.avoided_loss import ExposureItem, MoneyRange
from serac.domain.common import Range
from serac.domain.events import AssetType
from serac.domain.geo import AOI, ExposedAsset, Transect
from serac.errors import SeracError


class ExposureError(SeracError):
    """An AOI's exposure layer could not be read."""


@dataclass(frozen=True)
class ExposureBundle:
    """One AOI's exposure, plus what it is missing."""

    aoi_id: str
    aoi_name: str
    items: list[ExposureItem]
    assets: list[ExposedAsset]
    transects: list[Transect]
    capacities: dict[str, Range]
    gaps: list[str] = field(default_factory=list)

    @property
    def by_id(self) -> dict[str, ExposedAsset]:
        return {a.id: a for a in self.assets}

    @property
    def transect_ids(self) -> list[str]:
        return [t.id for t in self.transects]

    def asset(self, asset_id: str) -> ExposedAsset | None:
        return self.by_id.get(asset_id)


def load_exposure(repo: Path, aoi_id: str) -> ExposureBundle:
    """Read `data/aoi/<aoi_id>/` and build the exposure the loss engine will be given."""
    from serac.pipelines.aoi_build import read_aoi_dir

    directory = repo / "data" / "aoi" / aoi_id
    if not (directory / "aoi.json").exists():
        raise ExposureError(f"{directory}: no AOI there")
    files = read_aoi_dir(directory)
    return bundle_from(files.aoi, files.assets, files.transects)


def bundle_from(aoi: AOI, assets: list[ExposedAsset], transects: list[Transect]) -> ExposureBundle:
    """Build a bundle from already-loaded records (so tests need no AOI directory)."""
    items: list[ExposureItem] = []
    capacities: dict[str, Range] = {}
    for asset in assets:
        items.append(
            ExposureItem(
                asset_id=asset.id,
                asset_type=asset.asset_type,
                transect_id=asset.transect_id,
                replacement_value=_money_range(asset),
                population=asset.population,
            )
        )
        if asset.capacity_mw is not None and asset.replacement_value_note is None:
            capacities[asset.id] = asset.capacity_mw
    return ExposureBundle(
        aoi_id=aoi.id,
        aoi_name=aoi.name,
        items=items,
        assets=list(assets),
        transects=list(transects),
        capacities=capacities,
        gaps=_gaps(assets),
    )


def _money_range(asset: ExposedAsset) -> MoneyRange | None:
    """The recorded value as the published exposure contract carries it, or None."""
    value = asset.replacement_value
    if value is None:
        return None
    return MoneyRange(
        low=value.low,
        high=value.high,
        best=value.best,
        currency=value.currency,
        price_year=value.price_year,
        basis=(
            f"{value.kind} from {', '.join(value.source_refs)}; "
            f"covers {value.covers}; {value.basis}"
        ),
    )


def _gaps(assets: list[ExposedAsset]) -> list[str]:
    """The measured holes in the exposure layer, stated as facts about the committed data."""
    total = len(assets)
    no_transect = [a.id for a in assets if a.transect_id is None]
    valued = [a for a in assets if a.replacement_value is not None]
    searched = [a.id for a in assets if a.replacement_value_note is not None]
    unsearched = [
        a.id for a in assets if a.replacement_value is None and a.replacement_value_note is None
    ]
    settlements = [a for a in assets if a.asset_type == AssetType.settlement]
    no_population = [a.id for a in settlements if a.population is None]
    no_capacity = [
        a.id for a in assets if a.asset_type == AssetType.hydropower_plant and a.capacity_mw is None
    ]
    out = [f"{total - len(valued)} of {total} exposed asset(s) carry no replacement value."]
    if searched:
        out.append(
            f"{len(searched)} of them were searched for and none was found that qualifies "
            f"({', '.join(searched)}); no value is derived for these."
        )
    if unsearched:
        out.append(
            f"{len(unsearched)} of them have not been searched for ({', '.join(unsearched)}); a "
            "value can only come from the caller or, for hydropower, be derived from installed "
            "capacity under a stated assumption."
        )
    if valued:
        out.append(
            f"{len(valued)} asset(s) carry a published cost of the WHOLE project, in the money of "
            "its own year. It includes parts a flood may not reach, such as tunnels, and no "
            "source says what share is at risk."
        )
    if no_population:
        out.append(
            f"{len(no_population)} of {len(settlements)} settlement(s) carry population=null "
            f"({', '.join(no_population)}); no qualifying population source was fetched, so "
            "lives in a warned zone cannot be counted."
        )
    if no_transect:
        out.append(
            f"{len(no_transect)} asset(s) name no transect ({', '.join(no_transect)}), so no "
            "forecast arrival can be attached to them."
        )
    if no_capacity:
        out.append(
            f"{len(no_capacity)} hydropower asset(s) carry no installed capacity "
            f"({', '.join(no_capacity)})."
        )
    return out
