-- RFP security evaluation: weighted scores (0-5 and %) and knock-outs (synthetic bidders).
SELECT bidder, bidder_name,
       ROUND(SUM(weight * score), 2)             AS weighted_score_0_5,
       ROUND(100.0 * SUM(weight * score) / 5, 1) AS weighted_score_pct,
       MAX(knocked_out)                          AS knocked_out
FROM rfp_scores
GROUP BY bidder
ORDER BY knocked_out, weighted_score_pct DESC;
