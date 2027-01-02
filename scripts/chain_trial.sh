#!/bin/sh
# The trial of the whole chain at real servers, by docs/CHAIN_TRIAL.md: 96 hours.
#
#   scripts/chain_trial.sh OUT_DIR [more options of `serac stream trial`]
#
# Before it: read docs/CHAIN_TRIAL_START.md. Not before 7 January 2027 19:12 UTC (the program
# refuses), and not before the week's measurement is seen to have stopped. SERAC_REDIS_URL has to
# name a Redis that is empty (the program refuses one with messages on it), is used by nobody else
# and writes down each record. At least 10 GB of disk free.
# NEVER RUN AT A REAL SERVER. Every alert is status=Test; nobody is told.
#
# If the program dies: serac stream trial --out OUT_DIR --resume (the trial is then not passed).
#
# The stations are the twelve main streams of reports/live_reception/PLAN_WEEK.md, the servers the
# two defaults of serac in their order. SERAC_TRIAL_SERVERS names others: for a rehearsal with the
# made-up ones of tests/unit/streaming/made_up_seedlink.py.
set -eu
: "${SERAC_REDIS_URL:?name the Redis of the trial, for example redis://127.0.0.1:6399/0}"
cd "$(dirname "$0")/.."
OUT=${1:?give a new or empty folder for what is recorded}
shift
for key in NK.KKN..BHZ IO.EVN..HHZ IN.SHL..HHZ II.NIL.10.BHZ II.AAK.00.BHZ KR.FRU1..BHZ \
    KR.ARLS.00.HHZ KR.BOOM..BHZ KR.DRK.00.HHZ TJ.MANEM.00.HHZ TJ.MURGB.00.HHZ QZ.SHLS.00.HHZ; do
    set -- "$@" --stream "$key"
done
exec .venv/bin/serac stream trial --out "$OUT" \
    --server "${SERAC_TRIAL_SERVERS:-geofon.gfz.de:18000,rtserve.earthscope.org:18000}" "$@"
