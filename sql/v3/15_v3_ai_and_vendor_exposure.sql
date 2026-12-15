-- AI systems with governance gaps, and the vendor comparison outcome (disqualified bidders listed first).
SELECT 'AI system' AS item_type, system_id AS item, classification AS outcome, gap_count AS issues
FROM v3_ai_systems WHERE gap_count > 0 OR high_risk = 1
UNION ALL
SELECT 'Bidder', bidder, CASE qualified WHEN 1 THEN 'Qualified' ELSE 'Disqualified: ' || disqualification END, ROUND(weighted_score, 2)
FROM v3_vendor_comparison
ORDER BY item_type, issues DESC;
