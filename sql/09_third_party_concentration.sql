-- Third parties by number of critical or important functions supported.
SELECT t.id, t.name, t.tier, t.overall_concern, t.designated_ctpp,
       (SELECT COUNT(*) FROM third_party_cifs c WHERE c.third_party_id = t.id)          AS cifs_supported,
       (SELECT GROUP_CONCAT(c.cif) FROM third_party_cifs c WHERE c.third_party_id = t.id) AS cifs,
       (SELECT COUNT(*) FROM due_diligence d WHERE d.third_party_id = t.id AND d.result = 'Fail') AS due_diligence_failures
FROM third_parties t
ORDER BY cifs_supported DESC, t.id;
