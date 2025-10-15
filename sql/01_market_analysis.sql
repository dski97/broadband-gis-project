-- =====================================================
-- Market Analysis Queries
-- =====================================================
-- Run these in pgAdmin or DBeaver to analyze your data

-- =====================================================
-- 1. BOROUGH-LEVEL SUMMARY
-- =====================================================
-- Total population and demographics by borough

SELECT 
    b.borough_name,
    COUNT(c.geoid) as block_group_count,
    SUM(c.total_population) as total_population,
    ROUND(AVG(c.median_income)) as avg_median_income,
    SUM(c.total_households) as total_households,
    SUM(c.households_with_broadband) as households_with_broadband,
    ROUND(
        (SUM(c.households_with_broadband)::numeric / 
         NULLIF(SUM(c.total_households), 0) * 100), 
        2
    ) as broadband_adoption_pct,
    ROUND(b.area_sq_mi, 2) as area_sq_mi,
    ROUND(SUM(c.total_population) / b.area_sq_mi) as population_density
FROM 
    reference.boroughs b
LEFT JOIN 
    reference.census_block_groups c 
    ON ST_Within(ST_Centroid(c.geom), b.geom)
WHERE 
    c.total_population IS NOT NULL
GROUP BY 
    b.borough_name, b.area_sq_mi
ORDER BY 
    total_population DESC;


-- =====================================================
-- 2. UNDERSERVED AREAS
-- =====================================================
-- Block groups with low broadband adoption and high income
-- (Best expansion targets)

SELECT 
    c.geoid,
    b.borough_name,
    c.total_population,
    c.median_income,
    c.total_households,
    c.households_with_broadband,
    ROUND(
        (c.households_with_broadband::numeric / 
         NULLIF(c.total_households, 0) * 100), 
        2
    ) as broadband_adoption_pct,
    -- Opportunity score: high income + low adoption + high population
    ROUND(
        (c.median_income / 1000.0) * 
        (100 - (c.households_with_broadband::numeric / NULLIF(c.total_households, 0) * 100)) *
        (c.total_population / 1000.0),
        2
    ) as opportunity_score
FROM 
    reference.census_block_groups c
JOIN 
    reference.boroughs b 
    ON ST_Within(ST_Centroid(c.geom), b.geom)
WHERE 
    c.total_households > 100  -- Significant size
    AND c.median_income > 50000  -- Above poverty level
    AND c.total_population IS NOT NULL
    AND (c.households_with_broadband::numeric / NULLIF(c.total_households, 0)) < 0.80  -- <80% adoption
ORDER BY 
    opportunity_score DESC
LIMIT 20;


-- =====================================================
-- 3. HIGH-VALUE EXPANSION TARGETS
-- =====================================================
-- Areas with high income and population density

SELECT 
    c.geoid,
    b.borough_name,
    c.total_population,
    c.median_income,
    c.total_households,
    ROUND(ST_Area(c.geom::geography) / 1000000.0, 4) as area_sq_km,
    ROUND(c.total_population / (ST_Area(c.geom::geography) / 1000000.0)) as pop_density_per_sq_km,
    ROUND(c.total_households / (ST_Area(c.geom::geography) / 1000000.0)) as households_per_sq_km
FROM 
    reference.census_block_groups c
JOIN 
    reference.boroughs b 
    ON ST_Within(ST_Centroid(c.geom), b.geom)
WHERE 
    c.median_income > 75000  -- High income
    AND c.total_population > 500  -- Significant population
    AND c.total_population IS NOT NULL
ORDER BY 
    households_per_sq_km DESC
LIMIT 20;


-- =====================================================
-- 4. BOROUGH COMPARISON MATRIX
-- =====================================================
-- Compare all boroughs across key metrics

WITH borough_stats AS (
    SELECT 
        b.borough_name,
        COUNT(c.geoid) as block_groups,
        SUM(c.total_population) as population,
        ROUND(AVG(c.median_income)) as avg_income,
        SUM(c.total_households) as households,
        ROUND(
            (SUM(c.households_with_broadband)::numeric / 
             NULLIF(SUM(c.total_households), 0) * 100), 
            1
        ) as broadband_pct
    FROM 
        reference.boroughs b
    LEFT JOIN 
        reference.census_block_groups c 
        ON ST_Within(ST_Centroid(c.geom), b.geom)
    WHERE 
        c.total_population IS NOT NULL
    GROUP BY 
        b.borough_name
)
SELECT 
    borough_name,
    block_groups,
    TO_CHAR(population, '999,999,999') as population,
    TO_CHAR(avg_income, '$999,999') as avg_income,
    TO_CHAR(households, '999,999,999') as households,
    broadband_pct || '%' as broadband_adoption,
    -- Rank by opportunity (low adoption + high income)
    RANK() OVER (ORDER BY (100 - broadband_pct) * (avg_income / 1000) DESC) as expansion_priority
FROM 
    borough_stats
ORDER BY 
    expansion_priority;


-- =====================================================
-- 5. SPATIAL PROXIMITY ANALYSIS
-- =====================================================
-- Find block groups near Manhattan (potential fiber expansion)

SELECT 
    c.geoid,
    b.borough_name,
    c.total_population,
    c.median_income,
    ROUND(
        ST_Distance(
            ST_Centroid(c.geom)::geography,
            (SELECT ST_Centroid(geom)::geography FROM reference.boroughs WHERE borough_name = 'Manhattan')
        ) / 1000.0,
        2
    ) as distance_from_manhattan_km
FROM 
    reference.census_block_groups c
JOIN 
    reference.boroughs b 
    ON ST_Within(ST_Centroid(c.geom), b.geom)
WHERE 
    c.total_population IS NOT NULL
    AND b.borough_name != 'Manhattan'
    AND c.median_income > 60000
ORDER BY 
    distance_from_manhattan_km
LIMIT 30;


-- =====================================================
-- 6. CREATE MARKET OPPORTUNITY VIEW
-- =====================================================
-- Save analysis results as a reusable view

CREATE OR REPLACE VIEW market.v_expansion_opportunities AS
SELECT 
    c.geoid,
    b.borough_name,
    c.total_population,
    c.median_income,
    c.total_households,
    c.households_with_broadband,
    ROUND(
        (c.households_with_broadband::numeric / 
         NULLIF(c.total_households, 0) * 100), 
        2
    ) as broadband_adoption_pct,
    -- Market opportunity score
    ROUND(
        (c.median_income / 1000.0) * 
        (100 - (c.households_with_broadband::numeric / NULLIF(c.total_households, 0) * 100)) *
        (c.total_population / 1000.0),
        2
    ) as opportunity_score,
    c.geom
FROM 
    reference.census_block_groups c
JOIN 
    reference.boroughs b 
    ON ST_Within(ST_Centroid(c.geom), b.geom)
WHERE 
    c.total_households > 50
    AND c.total_population IS NOT NULL;

-- Query the view
SELECT * FROM market.v_expansion_opportunities 
ORDER BY opportunity_score DESC 
LIMIT 10;