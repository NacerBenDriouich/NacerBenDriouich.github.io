-- Data checks on the full national IPEDS 2023 files (every institution, not just DC).
-- Tables come from run.py:
--   directory (HD2023), retention (EF2023D), graduation (GR2023)
-- Graduation lines (GRTYPE) used for bachelor's-seeking students who started in fall 2017:
--   8 = adjusted cohort, 12 = graduated within 6 years, 13/14/15 = graduated in 4 / 5 / 6 years

-- One row per institution with the graduation lines side by side
CREATE VIEW grad_wide AS
SELECT
    unitid,
    MAX(CASE WHEN grtype = 8  THEN total END) AS cohort,
    MAX(CASE WHEN grtype = 12 THEN total END) AS grads_6yr,
    MAX(CASE WHEN grtype = 13 THEN total END) AS grads_in_4,
    MAX(CASE WHEN grtype = 14 THEN total END) AS grads_in_5,
    MAX(CASE WHEN grtype = 15 THEN total END) AS grads_in_6,
    MAX(CASE WHEN grtype = 8  THEN men END)   AS cohort_men,
    MAX(CASE WHEN grtype = 8  THEN women END) AS cohort_women,
    SUM(CASE WHEN total_flag NOT IN ('R', 'Z', 'A') THEN 1 ELSE 0 END) AS imputed_lines
FROM graduation
GROUP BY unitid
HAVING MAX(CASE WHEN grtype = 8 THEN total END) > 0;

CREATE VIEW check_results AS

-- 1. Graduates can never outnumber the cohort
SELECT 1 AS check_no, 'Graduates never exceed the cohort' AS check_name,
       COUNT(*) AS rows_checked,
       SUM(CASE WHEN grads_6yr > cohort THEN 1 ELSE 0 END) AS failed
FROM grad_wide

UNION ALL
-- 2. Graduates in 4, 5 and 6 years must add up to the 6-year total
SELECT 2, '4-, 5- and 6-year graduates add up to the 6-year total',
       COUNT(*),
       SUM(CASE WHEN grads_in_4 + grads_in_5 + grads_in_6 <> grads_6yr THEN 1 ELSE 0 END)
FROM grad_wide
WHERE grads_in_4 IS NOT NULL AND grads_in_5 IS NOT NULL AND grads_in_6 IS NOT NULL AND grads_6yr IS NOT NULL

UNION ALL
-- 3. Men + women must equal the total cohort
SELECT 3, 'Men + women = total cohort',
       COUNT(*),
       SUM(CASE WHEN cohort_men + cohort_women <> cohort THEN 1 ELSE 0 END)
FROM grad_wide
WHERE cohort_men IS NOT NULL AND cohort_women IS NOT NULL

UNION ALL
-- 4. Graduation values were reported by the school, not imputed by NCES
SELECT 4, 'Graduation values reported by the school, not imputed',
       COUNT(*),
       SUM(CASE WHEN imputed_lines > 0 THEN 1 ELSE 0 END)
FROM grad_wide

UNION ALL
-- 5. Retention rates were reported by the school, not imputed by NCES
SELECT 5, 'Retention rates reported by the school, not imputed',
       COUNT(*),
       SUM(CASE WHEN ret_rate_flag NOT IN ('R', 'Z') THEN 1 ELSE 0 END)
FROM retention
WHERE ret_rate IS NOT NULL

UNION ALL
-- 6. Published retention rate matches its own counts (allowing 1 point for rounding)
SELECT 6, 'Published retention rate matches its own counts',
       COUNT(*),
       SUM(CASE WHEN ABS(ROUND(100.0 * retained / cohort_adj) - ret_rate) > 1 THEN 1 ELSE 0 END)
FROM retention
WHERE ret_rate IS NOT NULL AND cohort_adj > 0

UNION ALL
-- 7. Rates are between 0 and 100
SELECT 7, 'Retention rates are between 0 and 100',
       COUNT(*),
       SUM(CASE WHEN ret_rate < 0 OR ret_rate > 100 THEN 1 ELSE 0 END)
FROM retention
WHERE ret_rate IS NOT NULL

UNION ALL
-- 8. Every school ID in the outcome files exists in the directory
SELECT 8, 'Every school ID in the outcome files exists in the directory',
       COUNT(*),
       SUM(CASE WHEN d.unitid IS NULL THEN 1 ELSE 0 END)
FROM (SELECT DISTINCT unitid FROM graduation
      UNION
      SELECT unitid FROM retention) AS ids
LEFT JOIN directory AS d ON d.unitid = ids.unitid;

-- The institutions behind any failed imputation check, for the issue log
CREATE VIEW imputed_values AS
SELECT d.instnm, 'retention rate' AS what, r.ret_rate_flag AS flag
FROM retention AS r
JOIN directory AS d ON d.unitid = r.unitid
WHERE r.ret_rate IS NOT NULL AND r.ret_rate_flag NOT IN ('R', 'Z')
UNION ALL
SELECT d.instnm, 'graduation lines', 'P'
FROM grad_wide AS g
JOIN directory AS d ON d.unitid = g.unitid
WHERE g.imputed_lines > 0;

-- How many institutions the checks covered
CREATE VIEW institutions_checked AS
SELECT COUNT(*) AS n
FROM (SELECT unitid FROM grad_wide
      UNION
      SELECT unitid FROM retention);
