"""The pre-registered hindcast benchmark for the M4 runout model.

The protocol is `reports/runout_benchmark/PREREGISTRATION.md`; its frozen numbers are in
`reports/runout_benchmark/protocol.json`. This package is the machinery that carries it out:

* `protocol`   the frozen numbers, hash-checked, and the solver gates;
* `packs`      what is known about each event, with inputs and observations in separate files;
* `profile`    flow paths over terrain, energy lines, sliding blocks, area filling;
* `emplace`    putting a published release thickness on the solver grid;
* `scoring`    the proper scores of section 8;
* `baselines`  B1 to B5, which need no simulation;
* `inference`  the design sample and the leave-one-site-out friction population;
* `rules`      the acceptance rules R1 to R8;
* `runner`     the ordered run, which refuses a solver the protocol does not admit.

Nothing here runs a runout model on import, and `runner` never reads an observation file.
"""
