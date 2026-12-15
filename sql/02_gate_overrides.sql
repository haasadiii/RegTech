-- Requirements whose conclusion differs from the score-only status:
-- this is where V1-style averaging would have masked a problem.
SELECT id, framework, ref, baseline_status, conclusion, gates, demonstrated_score, evidence_sufficiency
FROM requirements
WHERE gates <> '' AND baseline_status <> conclusion
ORDER BY framework, id;
