# r.avaflow — acquisition record

**r.avaflow 4.0G revision 7 was built and run on 31 December 2026, for one comparison on made-up ground. The comparison ended as "not done"**: r.avaflow gained or lost more than 2 % of the volume in 80 of 86 runs, and what that says about it is open.
Read `reports/ravaflow_comparison/README.md` before quoting any of it. serac's models do not use r.avaflow. AI agents did this and no person has reviewed it.

## The image

`docker build -t serac-ravaflow:local infra/docker/ravaflow` (2.5 GB; about 330 MB of packages are downloaded). **Never publish it.** It was built for arm64. The package's source is not in this repository and was not read: only its licence, readme, help page, build files and install script.
`segment_release_guard.c` is serac's own. It mends a fault of GRASS 8.4.1 that stopped r.avaflow after its work with small maps.
Four things differ from what its manual says or seems to say (amendments 1 to 3 of the plan): the release map is given as `hrelease`; the flag `e` is needed to get no pictures; the grids `vflowx` and `vflowy` hold depth times speed, pointing south and east; and a grid's header gives the corner under the name of a cell centre.

## History

Until 31 December 2026 this file said that it could not be
obtained. That was wrong when it was written, on 3 September 2026: the search had missed the public copies below.

## Where it is (found 2026-12-31)

| Source | What | Licence |
|---|---|---|
| [Zenodo record 14005917](https://zenodo.org/records/14005917) | version 4.0G, revision 6, public since October 2024; 328 MB with data | the package as a whole is CC BY 4.0; the code folder holds the **GNU GPL, version 3** |
| [the author's page](https://www.landslidemodels.org/r.avaflow/direct.php) | revision 7, September 2025; no registration step on the page; 0.15 MB | the same GPL version 3 file, byte for byte |

It needs Linux and GRASS GIS. No source file was opened. Before the build only the licence, readme and help
files were read, by range requests, on 2026-12-31. The GPL means: run r.avaflow as a separate program that exchanges files, and never copy, translate, link or
commit its code, nor publish an image that holds it without offering its source. serac stays Apache-2.0. This is an agent's reading, not legal advice.
How the two were compared is in `reports/ravaflow_comparison/PREREGISTRATION.md`; the steps, from building the container to the result, are in `HOWTO.md` beside it. `docs/STATE_OF_THE_ART.md` ranks this work.

## What was attempted, 2026-09-03

| Route | URL | Outcome |
|---|---|---|
| Official GRASS GIS addon | `https://grass.osgeo.org/grass83/manuals/addons/r.avaflow.html` | **404**. `r.avaflow` is not in the official `grass-addons` collection, so `g.extension extension=r.avaflow` cannot resolve it. |
| Public source repository | searched GitHub / GitLab for an upstream-maintained `r.avaflow` | none found, only third-party mirrors and forks. **The record does not mention Zenodo.** |
| Project site download | `https://www.avaflow.org/` | a form asks for name, institution and email; that registration was not performed. **The record does not mention the author's other site.** |
| Container base | GRASS GIS official images | amd64 only. This machine is macOS arm64; Docker buildx can emulate amd64 but slowly. |

The founder's decision, recorded in the Prompt 2 plan and made while serac believed
that r.avaflow could not be had: implement a documented
depth-averaged solver substitute in-repo and label it **NOT r.avaflow** everywhere. The label is still right.

## What serac uses instead

`serac-swe-voellmy` v0 — `src/serac/models/runout/solver.py`. A single-phase depth-averaged
Voellmy-Salm shallow-water solver with entrainment, verified against mass conservation, a
still-water lake, the analytic Ritter dam break and the analytic Voellmy terminal velocity. Its
governing equations, numerical scheme, CFL condition and boundary handling are documented in the
module docstring and in `reports/MODEL_CARD_runout.md`.

## What it cannot do that r.avaflow can

r.avaflow implements the Pudasaini multi-phase mass-flow model. `serac-swe-voellmy` does not:

* **No two- or three-phase physics.** r.avaflow solves separate solid, fine-solid and fluid
  phases with interfacial momentum transfer. serac solves one depth-averaged phase.
* **No phase separation.** r.avaflow can develop a fluid-rich front running ahead of a
  solid-rich body, a mechanism proposed for the long, fast runout of rock-ice cascades.
  serac's ice fraction only sets a mixture density; it cannot separate.
* **No phase-dependent entrainment or deposition**, no pore-pressure evolution, no explicit
  ice melt.

What the slope of this corridor implies, measured: **87.4%** of the Lhende / Bhote
Koshi / Trishuli thalweg is below **4.57 degrees** — the slope at which a Coulomb friction
coefficient of 0.08 can no longer drive the flow — so a coefficient above 0.08 cannot sustain
motion over most of it. The measurement is `thalweg_fraction_below_mu_threshold` in
`reports/runout/terrain.json`, generated by `scripts/runout_terrain_report.py`.

This does **not** mean that single-phase flow cannot travel the corridor, as this file said until
2026-12-24. With `mu` well below 0.08 and a numerical momentum loss removed, it does. The solver
behind the frozen ensemble (v0.2.0) had that loss, so how far its members went shows nothing about
single-phase physics. The current solver (v0.7.0) does not have it, and the ensemble has not been
re-run. See `reports/runout_range/REPORT.md`, which also covers D-Claw as an open two-phase
alternative, and `reports/MODEL_CARD_runout.md`.

## Outstanding

**Cross-validation against r.avaflow is outstanding.** One try, with one phase on made-up ground, gave no verdict (gap 216). Until it is done there is no multi-phase
reference against which to separate serac's structural biases from implementation error. Whoever goes on should record the outcome by editing this file.
