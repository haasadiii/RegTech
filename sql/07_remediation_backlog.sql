-- Remediation backlog by owner and priority.
SELECT owner,
       SUM(priority = 'P1') AS p1, SUM(priority = 'P2') AS p2, SUM(priority = 'P3') AS p3,
       COUNT(*) AS actions, MIN(due) AS earliest_due,
       SUM(status NOT IN ('Closed', 'Risk accepted')) AS open_actions
FROM remediation_actions
GROUP BY owner
ORDER BY p1 DESC, actions DESC, owner;
