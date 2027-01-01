"""Every field name a published contract or a watch report may have, file by file.

`validate-watch` fails on any name that is not on the list for the file it is in, and on any file
that has no list. A rule that looks for forbidden words loses: each version of it named the ways
to write a predicted failure date that someone had thought of, and the next one went through.

To publish a new field, add it here after answering one question: **could it hold the date, the
time left, or the probability of a slope failing?** If it could, it must not be published at all
(CLAUDE.md, "Things you must never claim", 1). Lists are per file because the answer is: an arrival
time belongs in `cascade-forecast`, where the failure has already happened, and nowhere near
`slope-watch-state`.

`name:*` is a field that admits keys the schema does not name. Review what is written into it.

The lists were made on 2026-12-24 from the files as committed, and read through by the Claude Code
session that wrote this module. No person has checked them yet. The times in them are observation,
acquisition and processing times, the time of a past event, and arrivals counted from a failure
that has happened. The probabilities are of a landslide dam having formed (`cascade-forecast`,
`avoided-loss`) and of a signal being a mass movement (`detection-candidate`).

Added on 2026-12-31 to `cascade-forecast`, and to `avoided-loss` which holds one: the names of
`transect_reach` and `volume_classes`. Their `probability` is the share of simulations in which a
flow that has already started arrives at a place, `horizon_min` is the length of a simulation, and
the counts are of simulations. None of them speaks of a slope that has not failed.
An agent proposed these 14 names. The owner was shown each with its meaning and approved them the
same day.

Added on 2027-01-01: the two lists for `sign-of-life` and `chain-state`, and `good_until_utc` on the
page `contracts/README.md`. They say which parts of serac's own chain are alive and up to when a
signal was heard; `good_until_utc` is how long such an answer may be shown. None of them speaks of
a slope. An agent proposed these names and the owner approved them the same day.
"""

from __future__ import annotations


def _names(listed: str) -> frozenset[str]:
    return frozenset(listed.split())


REVIEWED_NAMES: dict[str, frozenset[str]] = {
    # A page has no field list. This is the one time name it may use beyond the word rules.
    "contracts/README.md": _names("good_until_utc"),
    "contracts/aoi.v0.json": _names(
        """
        accessed_utc aoi_id authors claims_supported content_type countries created_by
        created_utc cube_epsg cube_extent_bbox_4326 doi epsg excerpt grid height id kind licence
        name notes peer_reviewed publisher record related_url resolution_m review_utc
        reviewed_by river_names sha256 source_refs sources stored_copy title url width x_max
        x_min y_max y_min year
        """
    ),
    "contracts/asset-scenario-loss.v0.json": _names(
        """
        arrival_time_min asset_id avoided_vs_baseline basis best blocked_by blocked_detail
        currency determined disputed estimates expected_loss flow_depth_m high lead_time_min low
        notes price_year qualifier replacement_value scenario_id source_ref source_refs unit
        """
    ),
    "contracts/avoided-loss-response.v0.json": _names(
        """
        arrival_time_min asset_id assumptions avoided_vs_baseline basis best blocked_by
        blocked_detail by_asset computed_utc contract_version currency determined disputed
        estimates expected_fatalities expected_loss flow_depth_m high lead_time_min
        lives_in_warned_zone losses low model name notes price_year provenance qualifier
        replacement_value request_id run_id scenario_id source_ref source_refs status unit
        version
        """
    ),
    "contracts/avoided-loss.v0.json": _names(
        """
        aoi_id arrival_after_breach_min arrival_time_min asset_id asset_type assumptions basis best
        breach_time_after_formation_min class_count class_number confidence_tier contract_version
        coordinates currency dam_height_m dam_location damming description detection_id disputed
        estimates event_id exposure footprint forecast forecast_id high horizon_min intervention
        issued_utc label lake_volume_m3 lead_time_min low model name notes origin_chainage_km
        origin_time_utc peak_discharge_m3s peak_stage_m population price_year probability provenance
        qualifier replacement_value request_id requested_utc requester run_id runout_km runs_arrived
        runs_failed runs_still_moving runs_stopped_short runs_used scenario_id scenarios
        secondary_surges shortfalls source_location source_ref source_refs source_volume_m3
        transect_arrivals transect_id transect_reach type unit used_volume_m3 version volume_classes
        volume_m3 widened
        """
    ),
    "contracts/cap-message.v0.json": _names(
        """
        addresses altitude area area_desc audience category ceiling certainty circle code
        contact contract_version deref_uri description digest effective event event_code expires
        geocode headline identifier incidents info instruction language mime_type msg_type note
        onset parameter polygon references resource resource_desc response_type restriction
        scope sender sender_name sent severity size source status urgency uri value value_name
        web xml
        """
    ),
    "contracts/cascade-forecast.v0.json": _names(
        """
        aoi_id arrival_after_breach_min arrival_time_min assumptions best
        breach_time_after_formation_min class_count class_number confidence_tier contract_version
        coordinates dam_height_m dam_location damming detection_id disputed estimates event_id
        footprint forecast_id high horizon_min issued_utc label lake_volume_m3 lead_time_min low
        model name notes origin_chainage_km origin_time_utc peak_discharge_m3s peak_stage_m
        probability provenance qualifier run_id runout_km runs_arrived runs_failed runs_still_moving
        runs_stopped_short runs_used secondary_surges shortfalls source_location source_ref
        source_refs source_volume_m3 transect_arrivals transect_id transect_reach type unit
        used_volume_m3 version volume_classes volume_m3 widened
        """
    ),
    "contracts/chain-state.v0.json": _names(
        """
        alive blind_streams blind_valleys caution condition contract_version expected
        good_until_utc heard_until_utc last_input_at_utc last_sign_utc link links missing
        newest_sample_utc stream unbroken_since_utc valley why worked_out_at_utc
        """
    ),
    "contracts/detection-candidate.v0.json": _names(
        """
        azimuth_deg azimuthal_gap_deg channel class_label class_probabilities
        class_probabilities:* components_used contract_version contributing_stations depth_km
        detected_at_stream_utc detection_id detector detector_version distance_km features
        features:* grid_spacing_km input_trace_ids is_stub latitude location longitude method
        model_sha256 network notes probability probability_calibration score sncl sncls
        source_location source_refs station station_score threshold uncertainty_radius_km
        variance_reduction window_end_utc window_start_utc
        """
    ),
    "contracts/detection-location.v0.json": _names(
        """
        azimuthal_gap_deg depth_km grid_spacing_km latitude longitude method source_refs
        uncertainty_radius_km variance_reduction
        """
    ),
    "contracts/envelope.v0.json": _names(
        """
        BaseModel:* causation_id contract_version message_id payload produced_at_utc producer
        replay_run_id schema_name schema_version stream_time_utc topic
        """
    ),
    "contracts/exposed-asset.v0.json": _names(
        """
        aoi_id asset_type basis best capacity_mw contract_version coordinates covers
        currency disputed estimates geometry geometry_quality high id kind low name
        notes population positional_accuracy_m price_year public_estimates qualifier
        reason replacement_value replacement_value_note source_ref source_refs status
        transect_id type unit
        """
    ),
    "contracts/fixture-manifest.v0.json": _names(
        """
        base_url bulk client contract_version end_utc event_id files kind licence
        licence_source_url missing notes npts path request retrieved_at_utc sampling_rate_hz
        sha256 size_bytes sncl start_utc station_level status tool url window
        """
    ),
    "contracts/force-history.v0.json": _names(
        """
        a_eff assumptions azimuthal_gap_deg band_s basis bootstrap cache_sha256 channel
        consistency_ratio contract_version depth_km detection_id dt_s duration_s earth_model
        event_id force_azimuth_deg force_east_n force_east_p05_n force_east_p95_n force_north_n
        force_north_p05_n force_north_p95_n force_up_n force_up_p05_n force_up_p95_n
        friction_coefficient greens grid_spacing_km impulse_ns inversion_method lambda_value
        latitude location longitude mass mass_kg_p05 mass_kg_p50 mass_kg_p95 method modelled
        n_draws n_samples network notes p05 p50 p95 peak_force_n provider provider_url
        regularisation resampled sample_interval_s seed slope_deg sncls source_location
        source_refs station station_weights station_weights:* status time_start_utc
        uncertainty_radius_km units value_m_s2 variance_reduction
        """
    ),
    "contracts/grid-spec.v0.json": _names(
        """
        aoi_id epsg height resolution_m width x_max x_min y_max y_min
        """
    ),
    "contracts/manifest-entry.v0.json": _names(
        """
        adapter adapter_version aoi_id bbox_4326 contract_version entry_id estimated_bytes
        event_id licence licence_source_url notes params params:* path product_id product_level
        provenance recorded_at retention retrieved_at serac_git_sha sha256 size_bytes source
        status time_end time_start url
        """
    ),
    "contracts/mass-estimate.v0.json": _names(
        """
        a_eff assumptions basis consistency_ratio friction_coefficient mass_kg_p05 mass_kg_p50
        mass_kg_p95 method notes p05 p50 p95 slope_deg units value_m_s2
        """
    ),
    "contracts/mass-movement-event.v0.json": _names(
        """
        accessed_utc agency_range aoi_id arrival_time_min asset_id asset_name asset_type authors
        basis best bulked_volume_m3 claims_supported content_type created_by created_utc
        dammed_river datetime_utc description disputed doi estimates event_group event_id
        excerpt failure_type fall_height_m fatalities field_notes field_notes:* high id impact
        infrastructure_impacts initially_reported_as kind lat lead_time_days licence lon low
        mag_type magnitude name notes observed_utc peak_velocity_ms peer_reviewed
        precursors_observed public_estimates publisher qualifier reason record related_seismic
        related_url review_utc reviewed_by rock_fraction role runout_km schema_version
        secondary_surge seismic sha256 single_force source_elevation_m source_location
        source_ref source_refs source_volume_m3 sources stage_rise_m stored_copy time title
        transect_id transect_observations uncertainty_radius_m uncertainty_s unit url usgs_id
        year
        """
    ),
    "contracts/replay-report.v0.json": _names(
        """
        bus cap_messages_emitted caveats chunk_seconds chunks_consumed chunks_published
        contains_synthetic contract_version counts detections_emitted detector
        distance_from_source_km elevation_m end_utc error event_id finished_at_utc first_cap
        first_chunk_to_first_detection_s first_detection first_detection_to_first_cap_s fixtures
        is_stub latitude longitude message_id name origin_time_source origin_time_utc
        origin_to_first_cap_s origin_to_first_detection_s params params:* path
        pending_after_drain produced_at_utc provenance replay_run_id score sha256 sncl speed
        start_utc started_at_utc stations status stream_time_latencies stream_time_utc
        total_run_s valid version wall_clock_latencies window
        """
    ),
    "contracts/seismic-trace.v0.json": _names(
        """
        channel contract_version data data_sha256 encoding end_time_utc fixture_path licence
        licence_source_url location network notes npts provenance quality retrieved_at
        sampling_rate_hz sequence server sncl source start_time_utc station trace_id units
        """
    ),
    "contracts/sign-of-life.v0.json": _names(
        """
        contract_version ending last_input_at_utc last_loss_at_utc last_output_id link
        newest_sample_utc number run_id said_at_utc stream streams trouble unbroken_since_utc
        unchanged_s
        """
    ),
    "contracts/slope-unit.v0.json": _names(
        """
        aoi_id area_m2 aspect_deg coordinates elevation_band_m geometry geometry_quality
        glacier_cover id lithology_tag mean_slope_deg notes permafrost_index source_refs type
        """
    ),
    "contracts/slope-watch-state.v0.json": _names(
        """
        aoi_id as_of_utc contract_version insufficient_reason los_acceleration_mm_yr2
        los_sensitivity_signed los_velocity_mm_yr median_coherence method_id n_samples notes
        preregistration_sha256 score score_basis tier unit_id
        """
    ),
    "contracts/source-ref.v0.json": _names(
        """
        accessed_utc authors claims_supported content_type doi excerpt id kind licence
        peer_reviewed publisher related_url sha256 stored_copy title url year
        """
    ),
    "contracts/transect.v0.json": _names(
        """
        aoi_id chainage_km coordinates cross_section geometry_quality id name notes point
        positional_accuracy_m source_refs type
        """
    ),
    "contracts/watch-anomaly-score.v0.json": _names(
        """
        as_of contract_version insufficient_reason max_input_time model_name model_version score
        tier unit_id
        """
    ),
    "reports/watch/backtest_*.json": _names(
        """
        aoi_id area_by_elevation_band area_fraction area_km2 area_m2 aspect_deg available
        best_tier_reached caveat concurrent_other_watch_units_at_first_watch dem_source_sha256
        disclaimer elevated elevation_m event_id ever_measurable ever_measurable_by_best_tier
        ever_measurable_units failure_time_utc final_step_elevated
        final_step_insufficient_by_reason final_step_observable final_step_quiet_and_observed
        final_step_reason final_step_tier final_step_watch first_step first_watch_step
        generated_at glacier_cover insufficient_data labelled_unit labelling last_step
        lead_time_days_to_first_elevated lead_time_days_to_first_watch los_sensitivity_signed
        low_coherence low_los_sensitivity max_m max_watch_units_per_step mean_slope_deg
        median_insufficient_units_per_step median_m median_watch_units_per_step min_m n_elevated
        n_insufficient_data n_other_watch n_pixels n_quiet n_steps n_units
        n_units_intersecting_zone n_units_total n_watch never_measurable_by_final_step_reason
        observability outside_footprint overlap_m2 p05_m p95_m quiet reached_elevated
        reached_watch rule runners_up source_zone_elevation source_zone_neighbourhood
        source_zone_summary step steps steps_by_target_tier steps_measurable steps_total summary
        target_reason target_score target_tier target_velocity_mm_yr thresholds too_few_samples
        too_little_history unit_id units_ever_measurable units_never_measurable
        units_never_observable units_observable_at_any_step units_total watch
        """
    ),
    "reports/watch/insar_jobs_*.json": _names(
        """
        aoi_id bytes_retained bytes_transient bytes_transient_total credits_spent errors failed
        harvested jobs_submitted last_run pairs_planned path_number pending plan_sha256
        submitted_total succeeded_harvested
        """
    ),
    "reports/watch/mintpy_*.json": _names(
        """
        aoi_id col config_path config_sha256 elapsed_s epsg failed failed_pass finished_at
        format generated_at geometry_files grid heading_deg height incidence inputs_dir
        mean_incidence_deg n_candidates n_pairs_failed n_pairs_planned n_pairs_prepared
        n_pairs_skipped pass1 pass2 pass2_stderr_tail path_number prepared_stack reference_point
        resolution_m returncode row rule slope_deg started_at status step_timings_s
        temporal_coherence timeseries_path tropospheric_correction velocity_path width x_min
        y_max
        """
    ),
    "reports/watch/optical_*.json": _names(
        """
        acquired_at aoi_id chip_px cloud_fraction days displacement_m generated_at n_chips
        n_scenes n_stable_chips n_stable_pixels n_units_measured n_units_significant
        noise_floor_caveat noise_floor_definition noise_floor_degenerate
        noise_floor_heavy_tailed noise_floor_m noise_floor_p95_m not_autorift pairs path pixel_m
        product_id reason reference reference_date scenes secondary secondary_date significant
        status step_px top_units tracker_id unit_id window
        """
    ),
    "reports/watch/slope_units_*.json": _names(
        """
        aoi_id aspect_octants aspect_smooth_window available delineation_sha256 dem_resampling
        dem_source_path dem_source_sha256 elevation_band_m epsg generated_at glacier_outlines
        known_gap labels_path licence median_area_km2 method_description method_id min_area_m2
        min_slope_deg n_glaciers_in_aoi n_units parameters parquet_path reason regions
        resolution_m slope_unit_records_path slope_unit_records_written source_urls
        total_area_km2 version
        """
    ),
    "reports/watch/track_selection_*.json": _names(
        """
        aoi_id burst_listing candidates coverage dem_source_path dem_source_sha256 eligible
        first_acquisition flight_direction heading_deg incidence_basis incidence_deg
        ineligibility_reasons last_acquisition layover_fraction layover_shadow_fraction
        los_sensitivity max_gap_days median_gap_days n_bursts n_scenes path_number rule_sha256
        score selected_path selected_reason selection_rule shadow_fraction slope_mask_min_deg
        slope_mask_pixels subswaths window_end window_start
        """
    ),
    "reports/watch/watch_cube_*.json": _names(
        """
        aoi_id col corrections_applied cube_path first_epoch last_epoch median_coherence_loss
        mintpy_reference_point n_candidates n_epochs n_units row rule slope_deg
        temporal_coherence timeseries_file tropospheric_correction units_inside_footprint
        units_with_any_measurement
        """
    ),
    "reports/watch/v2/network_gap.json": _names(
        """
        aois burst_ids chamoli-rishiganga first generated_at generated_by largest_gap
        largest_gap_days last lhende-khola-trishuli listing_sha256 method n_acquisitions
        n_pairs new_acquisitions new_pairs ordered pairs_across_the_largest_gap pairs_to_order
        path_number title v1_network v1_pairs_the_plan_no_longer_contains v2_plan
        """
    ),
    # A synthetic study. Names with spaces are its made-up cases, and "watch" is an alert tier.
    "reports/watch/v2/noise_study.json": _names(
        """
        adopted after_a_restart assumptions chained_median changing_pixel_sets
        days_since_restart draws dropout epochs epochs_behind_a_velocity epochs_required
        false_alarms_on_static_ground false_alarms_on_static_ground_by_winter generated_at
        generated_by level_15_epochs_adopted level_15_epochs_adopted_level_change_sd_mm
        level_15_epochs_adopted_mm_yr level_15_epochs_adopted_velocity_sd_mm_yr
        level_30_epochs level_5_epochs level_all_epochs level_drift_without_dropout mean
        median_days_to_watch median_days_to_watch_at_20_mm_yr median_days_to_watch_at_40_mm_yr
        missed_detections_under_shared_los_noise moving no_restart notes
        onset_days_after_restart pixel_noise_mm pixels_per_unit plain plain_median
        plain_median_level_change_sd_mm plain_median_mm_yr plain_median_velocity_sd_mm_yr
        provenance rate_change_mm_yr rate_mm_yr restarted_mm_yr revisit_days sd share_moving
        share_of_dropout_unit_steps_scored share_of_static_unit_steps_scored
        share_of_steps_not_scored share_of_steps_pixel_set_changed share_of_steps_quiet
        share_of_units_never_scored share_reaching_elevated
        share_reaching_elevated_highest_draw share_reaching_elevated_lowest_draw
        share_reaching_watch share_reaching_watch_at_20_mm_yr share_reaching_watch_at_40_mm_yr
        share_reaching_watch_highest_draw share_reaching_watch_lowest_draw share_scored
        shared_los_noise_mm static title trailing_velocity_mm_yr unbroken_mm_yr
        velocity_read_after_a_restart velocity_sd_mm_yr velocity_when_part_of_a_unit_moves
        watch_rate watch_rate_dropout_units watch_rate_static_units
        watch_rate_static_units_by_set watch_rate_steady_units watch_steps_per_static_unit
        winter years
        """
    )
    | {
        "30 pixels every summer, 6 others for a month in half the winters",
        "30 pixels, 192 days out, 6 others for one epoch in a quarter of the years",
        "30 pixels, 192 days out, 6 others for one epoch in half the years",
        "30 pixels, 192 days out, no strays",
        "6 pixels replaced once by 36, of which 2 the same",
        "60 % of pixels out, 1 to 4 months",
        "60 % out, 5 mm extra noise within 3 epochs of a dropout",
        "60 % out, each returning pixel shifted by sd 5 mm",
        "60 % out, seasonal cycle of 0 to 20 mm per pixel",
        "60 % start moving at 80 mm/yr, only they drop",
        "75 % of pixels start moving at 80 mm/yr",
        "90 % out, 3 to 6 months",
        "all out together, 192 days",
        "all out together, 5 months",
        "all out, 2 to 6 months, staggered",
        "all pixels start moving at 80 mm/yr",
        "level_15_epochs_adopted, guard at 0.5",
        "level_15_epochs_adopted, guard at 0.67",
        "levels sd 0 mm, chained_median",
        "levels sd 0 mm, level_15_epochs_adopted",
        "levels sd 0 mm, plain_median",
        "levels sd 10 mm, chained_median",
        "levels sd 10 mm, level_15_epochs_adopted",
        "levels sd 10 mm, plain_median",
        "levels sd 30 mm, chained_median",
        "levels sd 30 mm, level_15_epochs_adopted",
        "levels sd 30 mm, plain_median",
        "pixel rates sd 10 mm/yr, faster half drops",
        "pixel rates sd 10 mm/yr, random dropout",
        "restart, 8 scored steps of its own",
        "restart, adopted",
        "restart, no score for 15 months",
        "restart, no score for a year",
        "same pixels return, no restart",
        "static, no dropout",
        "static, winter dropout, equal levels",
        "static, winter dropout, levels sd 10 mm",
        "static, winter dropout, levels sd 30 mm",
        "summers only, 4 pixels at 90 % a year, 36 at 15 %",
        "summers only, 40 pixels at 30 % a year",
        "summers only, 6 pixels at 90 % a year, 34 at 15 %",
        "summers only, 8 pixels at 90 % a year, 32 at 30 %",
    },
    "reports/watch/v2/track_rescore.json": _names(
        """
        +2.7 -2.7 aois at_geometry_delivered_in_v1 at_mean_of_all_subswaths
        at_processed_subswaths below_sensitivity_floor candidates chamoli-rishiganga
        committed_listing coverage decided_whatever_the_incidence_error dem dem_sha256 east
        eligible flight_direction generated_at generated_by heading_deg incidence_deg
        incidence_error layover_fraction layover_or_shadow layover_shadow_fraction
        lhende-khola-trishuli lost_ground_at_processed_subswaths max_gap_days method n_scenes
        north path_number processed_subswaths refetched_listing rule_sha256 score
        score_if_incidence_is_off_by score_v1 selected_at_mean_of_all_subswaths
        selected_at_processed_subswaths selected_path selected_path_v1 sha256 shadow_fraction
        share_of_ground_above_the_sensitivity_floor_that_is_blocked slope_mask_pixels
        slope_mask_pixels_v1 south status subswaths title west
        """
    ),
}
