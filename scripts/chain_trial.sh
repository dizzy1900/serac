#!/bin/sh
# The trial of the whole chain at real servers, by docs/CHAIN_TRIAL.md: 96 hours.
#
#   scripts/chain_trial.sh OUT_DIR
#
# Before it: not before 7 January 2027 19:12 UTC (the program refuses), and not before the week's
# measurement is seen to have stopped. Redis has to run (SERAC_REDIS_URL) and write down each record.
# The Redis has to be empty: the program refuses one with messages on it. At least 10 GB of disk free. NEVER RUN AT A REAL SERVER. Every alert is status=Test; nobody is told.
#
# If the program dies: serac stream trial --out OUT_DIR --resume (the trial is then not passed).
#
# The stations are the twelve main streams of reports/live_reception/PLAN_WEEK.md, the servers the
# two defaults of serac in their order.
set -eu
cd "$(dirname "$0")/.."
OUT=${1:?give a new or empty folder for what is recorded}
set --
for key in NK.KKN..BHZ IO.EVN..HHZ IN.SHL..HHZ II.NIL.10.BHZ II.AAK.00.BHZ KR.FRU1..BHZ \
    KR.ARLS.00.HHZ KR.BOOM..BHZ KR.DRK.00.HHZ TJ.MANEM.00.HHZ TJ.MURGB.00.HHZ QZ.SHLS.00.HHZ; do
    set -- "$@" --stream "$key"
done
exec .venv/bin/serac stream trial --out "$OUT" \
    --server geofon.gfz.de:18000,rtserve.earthscope.org:18000 "$@"
