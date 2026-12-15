-- Controls whose operating effectiveness is not demonstrated, and how much
-- Note: the assurance gap of a risk can depend on several untested controls; it is not attributable to one control alone.
-- residual risk depends on them (asserted vs demonstrated).
SELECT c.id AS control_id, c.name, c.key_control, c.operating_basis, c.score_asserted,
       COUNT(DISTINCT rk.risk_id) AS risks_relying,
       ROUND(SUM(r.residual_demonstrated - r.residual_asserted), 2) AS linked_risks_total_assurance_gap,
       GROUP_CONCAT(DISTINCT rk.risk_id) AS risk_ids
FROM controls c
JOIN risk_controls rk ON rk.control_id = c.id AND rk.score_override IS NULL
JOIN risks r ON r.id = rk.risk_id
WHERE c.operating_basis <> 'Demonstrated'
GROUP BY c.id
ORDER BY linked_risks_total_assurance_gap DESC, c.id;
