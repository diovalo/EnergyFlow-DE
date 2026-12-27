SELECT technology,sum(generation_mwh) AS mwh
FROM dw.fact_generation
WHERE start_utc>=TIMESTAMPTZ '2024-12-31 23:00:00+00'
  AND start_utc<TIMESTAMPTZ '2025-12-31 23:00:00+00'
GROUP BY technology ORDER BY technology
