"""Path calibration for the force-history inversion: how wrong is PREM on Himalayan paths?

Measured with shallow regional earthquakes of known mechanism, never with a landslide record.
The protocol in `reports/lfh_paths/protocol.json` was committed before any earthquake waveform
was fetched; `protocol.py` loads it, pins it by hash and reproduces its event list from the
committed catalogue fixtures.
"""
