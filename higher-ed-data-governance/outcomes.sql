-- Retention and graduation rates for 12 DC-area universities.
-- Selection: four-year public and private nonprofit schools in the DC metro area (CBSA 47900)
-- with a 2017 cohort of 150+, minus four smaller colleges on the outer edge of the metro area.

CREATE TABLE dc_schools (unitid INTEGER PRIMARY KEY, short_name TEXT);
INSERT INTO dc_schools VALUES
    (131159, 'American'),          (131283, 'Catholic'),
    (131399, 'UDC'),               (131450, 'Gallaudet'),
    (131469, 'George Washington'), (131496, 'Georgetown'),
    (131520, 'Howard'),            (131876, 'Trinity Washington'),
    (162007, 'Bowie State'),       (163286, 'UMD College Park'),
    (232186, 'George Mason'),      (232706, 'Marymount');

-- Cohort (line 8) and graduates within 6 years (line 12) for each group, side by side
CREATE VIEW dc_grad AS
SELECT
    g.unitid,
    MAX(CASE WHEN grtype = 8  THEN total END) AS cohort,
    MAX(CASE WHEN grtype = 12 THEN total END) AS grads_6yr,
    MAX(CASE WHEN grtype = 13 THEN total END) AS grads_in_4,
    MAX(CASE WHEN grtype = 8  THEN men END)   AS cohort_men,
    MAX(CASE WHEN grtype = 12 THEN men END)   AS grads_men,
    MAX(CASE WHEN grtype = 8  THEN women END) AS cohort_women,
    MAX(CASE WHEN grtype = 12 THEN women END) AS grads_women
FROM graduation AS g
JOIN dc_schools AS s ON s.unitid = g.unitid
GROUP BY g.unitid;

-- Final numbers. Any rate whose group has fewer than 10 students is left blank (NULL).
CREATE VIEW school_outcomes AS
SELECT
    s.unitid,
    d.instnm AS name,
    s.short_name,
    CASE WHEN d.sector = 1 THEN 'Public' ELSE 'Private nonprofit' END AS control,
    d.hbcu = 1 AS hbcu,
    g.cohort,
    r.ret_rate AS retention,
    ROUND(100.0 * g.grads_in_4 / g.cohort, 1) AS grad4,
    ROUND(100.0 * g.grads_6yr  / g.cohort, 1) AS grad6,
    CASE WHEN g.cohort_men   >= 10 THEN ROUND(100.0 * g.grads_men   / g.cohort_men, 1)   END AS grad6_men,
    CASE WHEN g.cohort_women >= 10 THEN ROUND(100.0 * g.grads_women / g.cohort_women, 1) END AS grad6_women
FROM dc_schools AS s
JOIN directory AS d ON d.unitid = s.unitid
JOIN dc_grad   AS g ON g.unitid = s.unitid
LEFT JOIN retention AS r ON r.unitid = s.unitid;

-- Which values were hidden, so the page can say so
CREATE VIEW hidden_values AS
SELECT s.short_name, 'men' AS grp, g.cohort_men AS group_size
FROM dc_grad AS g JOIN dc_schools AS s ON s.unitid = g.unitid
WHERE g.cohort_men < 10
UNION ALL
SELECT s.short_name, 'women', g.cohort_women
FROM dc_grad AS g JOIN dc_schools AS s ON s.unitid = g.unitid
WHERE g.cohort_women < 10;
