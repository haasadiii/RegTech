-- V3 exposure summary used to reconcile SQL with the Python engine (one row).
SELECT
  (SELECT SUM(key_failed) FROM v3_control_states)                                AS key_controls_failed,
  (SELECT COUNT(*) FROM v3_control_states WHERE v3_state = 'Effective')          AS controls_effective,
  (SELECT COUNT(*) FROM v3_incidents WHERE critical_services = 1
       AND (malicious_access = 1 OR other_thresholds_met >= 2))                  AS major_incidents,
  (SELECT SUM(high_risk) FROM v3_ai_systems)                                     AS ai_high_risk,
  (SELECT SUM(qualified) FROM v3_vendor_comparison)                              AS qualified_bidders,
  (SELECT COUNT(*) FROM v3_evidence_register
       WHERE used_in_conclusions = 'Yes' AND days_to_expiry < 0)                 AS evidence_expired,
  (SELECT COUNT(*) FROM requirements WHERE status_class = 'met')                 AS requirements_met,
  (SELECT COUNT(*) FROM risks WHERE appetite_status <> 'Within appetite')        AS risks_above_appetite;
