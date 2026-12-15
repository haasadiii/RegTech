-- Outdated or missing evidence by control owner.
SELECT c.owner,
       SUM(e.status = 'Outdated') AS outdated,
       SUM(e.status = 'Missing')  AS missing,
       GROUP_CONCAT(e.id || ' (' || e.status || ')', '; ') AS items
FROM evidence e
JOIN controls c ON c.id = e.control_id
WHERE e.status <> 'Available'
GROUP BY c.owner
ORDER BY (outdated + missing) DESC, c.owner;
