-- Regulatory assessment conclusions by framework (V2, after gates).
SELECT framework,
       COUNT(*)                                            AS requirements,
       SUM(status_class = 'met')                           AS met,
       SUM(status_class = 'partial')                       AS partial,
       SUM(status_class = 'not_met')                       AS not_met,
       SUM(status_class = 'unable')                        AS unable_to_conclude,
       SUM(status_class = 'na')                            AS not_applicable,
       ROUND(AVG(demonstrated_score), 3)                   AS avg_demonstrated_score,
       ROUND(100.0 * SUM(status_class = 'met')
             / NULLIF(SUM(status_class <> 'na'), 0), 1)    AS pct_met_of_applicable
FROM requirements
GROUP BY framework
ORDER BY requirements DESC, framework;
