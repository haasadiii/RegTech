-- Evidence expiry monitoring: per control, items used in conclusions that are expired or expire within 90 days.
SELECT e.control_id,
       c.name,
       c.key_control,
       SUM(e.days_to_expiry < 0)                          AS expired,
       SUM(e.days_to_expiry BETWEEN 0 AND 90)             AS expiring_90d,
       MIN(e.days_to_expiry)                              AS min_days_to_expiry
FROM v3_evidence_register e
JOIN v3_control_states c ON c.control_id = e.control_id
WHERE e.used_in_conclusions = 'Yes'
GROUP BY e.control_id, c.name, c.key_control
HAVING expired > 0 OR expiring_90d > 0
ORDER BY c.key_control DESC, expired DESC, min_days_to_expiry;
