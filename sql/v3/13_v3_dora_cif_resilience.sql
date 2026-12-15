-- DORA: per critical or important function, providers, recovery result and open major incidents.
SELECT r.cif,
       r.function,
       r.rto_target, r.achieved_rto, r.rpo_target, r.achieved_rpo, r.status,
       (SELECT GROUP_CONCAT(tc.third_party_id, ', ') FROM third_party_cifs tc WHERE tc.cif = r.cif) AS providers,
       (SELECT COUNT(*) FROM third_party_cifs tc WHERE tc.cif = r.cif)                          AS provider_count
FROM v3_rto_rpo r
ORDER BY (r.status <> 'Within objectives') DESC, r.cif;
