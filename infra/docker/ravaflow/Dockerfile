# syntax=docker/dockerfile:1
# r.avaflow 4.0G, revision 7, for the comparison in reports/ravaflow_comparison/ (step 4 of HOWTO.md).
#
#   docker build -t serac-ravaflow:local infra/docker/ravaflow
#
# NEVER PUBLISH THE IMAGE. r.avaflow is under the GNU GPL, version 3, and stays a separate program:
# this file is serac's own recipe (Apache-2.0) and holds nothing of it. The package is fetched from
# its author's site and must have the checksum that data/manifest.jsonl gives.
# Build it for the processor of the machine that runs it; an emulated one makes the times useless.
FROM debian:trixie@sha256:db311a288aef4e4e0a3c2c1de9a948150774c7a16ac449fc117c899faff8902c

RUN apt-get update -qq \
 && DEBIAN_FRONTEND=noninteractive nice -n 19 apt-get install -qq -y --no-install-recommends \
      grass grass-dev grass-doc build-essential python3-numpy python3-pil unzip \
 && rm -rf /var/lib/apt/lists/*

# g.extension stops without git, also for a folder on disk, and asks GRASS's own add-on repository for
# the name of its branch while it writes the help pages
RUN apt-get update -qq && apt-get install -qq -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --uid 1000 flow
USER flow
ENV HOME=/home/flow LANG=C.UTF-8
WORKDIR /home/flow

ADD --chown=flow --checksum=sha256:8301b4804f45e228633aa823caba4a3387a47f8bd143cf5569fdc5a9f95ad3a7 \
    https://www.landslidemodels.org/r.avaflow/software/r.avaflow.40G.zip /home/flow/package/r.avaflow.40G.zip

# Its own install script is not run: it wants administrator rights and adds foreign repositories.
RUN cd package && unzip -q r.avaflow.40G.zip \
 && nice -n 19 grass --tmp-project XY --exec \
      g.extension extension=r.avaflow.40G url=/home/flow/package/r.avaflow.40G \
 && grass --tmp-project XY --exec sh -c 'command -v r.avaflow.40G && command -v r.avaflow.main'

# A fault of GRASS 8.4.1 itself, with small maps; the file says which. r.avaflow is not changed.
COPY segment_release_guard.c /home/flow/
RUN gcc -O2 -Wall -Werror -shared -fPIC -I/usr/lib/grass84/include \
      -o /home/flow/segment_release_guard.so segment_release_guard.c
ENV LD_PRELOAD=/home/flow/segment_release_guard.so
