-- Integrity and reconciliation checks: every row must return PASS.
SELECT 'Every applicable requirement has a mapped control' AS check_name,
       CASE WHEN (SELECT COUNT(*) FROM requirements r WHERE r.applicability <> 'Not applicable'
                  AND NOT EXISTS (SELECT 1 FROM requirement_controls rc WHERE rc.requirement_id = r.id)) = 0
            THEN 'PASS' ELSE 'FAIL' END AS result
UNION ALL
SELECT 'No Compliant/Aligned conclusion with insufficient evidence',
       CASE WHEN (SELECT COUNT(*) FROM requirements WHERE status_class = 'met' AND evidence_sufficiency <> 'Sufficient') = 0
            THEN 'PASS' ELSE 'FAIL' END
UNION ALL
SELECT 'No Compliant/Aligned conclusion relying on a failed key control',
       CASE WHEN (SELECT COUNT(*) FROM requirements r JOIN requirement_controls rc ON rc.requirement_id = r.id
                  JOIN controls c ON c.id = rc.control_id
                  WHERE r.status_class = 'met' AND c.key_control = 1 AND c.assessed_effectiveness IN ('Weak','Ineffective')) = 0
            THEN 'PASS' ELSE 'FAIL' END
UNION ALL
SELECT 'No Compliant/Aligned conclusion relying on an untested control',
       CASE WHEN (SELECT COUNT(*) FROM requirements r JOIN requirement_controls rc ON rc.requirement_id = r.id
                  JOIN controls c ON c.id = rc.control_id
                  WHERE r.status_class = 'met' AND c.operating_basis <> 'Demonstrated') = 0
            THEN 'PASS' ELSE 'FAIL' END
UNION ALL
SELECT 'Every gap is covered by a remediation action (directly or via its controls)',
       CASE WHEN (SELECT COUNT(*) FROM gaps g WHERE NOT EXISTS (SELECT 1 FROM action_gaps ag WHERE ag.gap_id = g.id)
                  AND NOT EXISTS (SELECT 1 FROM remediation_actions a WHERE instr('; ' || g.linked_controls || ';', '; ' || a.control_id || ';') > 0)) = 0
            THEN 'PASS' ELSE 'FAIL' END
UNION ALL
SELECT 'Residual never exceeds inherent',
       CASE WHEN (SELECT COUNT(*) FROM risks WHERE residual_demonstrated > inherent_score) = 0 THEN 'PASS' ELSE 'FAIL' END
UNION ALL
SELECT 'Demonstrated residual >= asserted residual',
       CASE WHEN (SELECT COUNT(*) FROM risks WHERE residual_demonstrated < residual_asserted) = 0 THEN 'PASS' ELSE 'FAIL' END
UNION ALL
SELECT 'No remediation action reported as closed (none performed in synthetic data)',
       CASE WHEN (SELECT COUNT(*) FROM remediation_actions WHERE status = 'Closed' AND retest_result <> 'Passed') = 0 THEN 'PASS' ELSE 'FAIL' END
UNION ALL
SELECT 'RFP criterion weights sum to 1',
       CASE WHEN (SELECT ABS(SUM(weight) - 1.0) FROM (SELECT DISTINCT criterion, weight FROM rfp_scores)) < 1e-9 THEN 'PASS' ELSE 'FAIL' END;
