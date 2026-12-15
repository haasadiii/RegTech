-- Failed key controls and the obligations and risks they affect.
SELECT c.id AS control_id, c.name, c.assessed_effectiveness, c.owner,
       COUNT(DISTINCT rc.requirement_id) AS requirements_affected,
       GROUP_CONCAT(DISTINCT rc.requirement_id) AS requirement_ids,
       (SELECT GROUP_CONCAT(DISTINCT k.risk_id) FROM risk_controls k WHERE k.control_id = c.id) AS risk_ids
FROM controls c
LEFT JOIN requirement_controls rc ON rc.control_id = c.id
WHERE c.key_control = 1 AND c.assessed_effectiveness IN ('Weak', 'Ineffective')
GROUP BY c.id
ORDER BY requirements_affected DESC;
