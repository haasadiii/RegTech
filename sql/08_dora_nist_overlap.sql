-- DORA requirements and the NIST CSF 2.0 outcomes evidenced by the same controls
-- (illustrative overlap, not an official mapping).
SELECT d.requirement_id AS dora_requirement,
       n.requirement_id AS nist_outcome,
       GROUP_CONCAT(DISTINCT d.control_id) AS shared_controls
FROM requirement_controls d
JOIN requirements rd ON rd.id = d.requirement_id AND rd.framework = 'DORA'
JOIN requirement_controls n ON n.control_id = d.control_id
JOIN requirements rn ON rn.id = n.requirement_id AND rn.framework = 'NIST_CSF'
GROUP BY d.requirement_id, n.requirement_id
ORDER BY d.requirement_id, n.requirement_id;
