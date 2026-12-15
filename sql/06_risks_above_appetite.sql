-- Risks above appetite on the demonstrated basis, with the asserted-basis view.
SELECT id, category, title, inherent_score, residual_demonstrated, residual_asserted,
       appetite, tolerance, appetite_status, status_if_asserted,
       CASE breach_due_to_untested WHEN 1 THEN 'Yes' ELSE 'No' END AS breach_due_to_untested,
       treatment, plan_due
FROM risks
WHERE appetite_status <> 'Within appetite'
ORDER BY residual_demonstrated DESC;
