-- =====================================================
-- Broadband GIS Database Initialization Script
-- =====================================================
-- Run this in pgAdmin or DBeaver to set up the database

-- Create database
CREATE DATABASE broadband_gis
    WITH 
    ENCODING = 'UTF8'
    LC_COLLATE = 'English_United States.1252'
    LC_CTYPE = 'English_United States.1252'
    TABLESPACE = pg_default
    CONNECTION LIMIT = -1;

-- Connect to the new database (do this manually in your client)
-- \c broadband_gis

-- Enable PostGIS extension
CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS postgis_topology;

-- Verify PostGIS installation
SELECT PostGIS_Version();

-- =====================================================
-- CREATE SCHEMAS (logical organization)
-- =====================================================

CREATE SCHEMA IF NOT EXISTS infrastructure;
COMMENT ON SCHEMA infrastructure IS 'Physical network infrastructure - fiber, nodes, cables';

CREATE SCHEMA IF NOT EXISTS customers;
COMMENT ON SCHEMA customers IS 'Customer data - addresses, service tiers, accounts';

CREATE SCHEMA IF NOT EXISTS planning;
COMMENT ON SCHEMA planning IS 'Network planning and expansion data';

CREATE SCHEMA IF NOT EXISTS market;
COMMENT ON SCHEMA market IS 'Market analysis - demographics, competitors, opportunities';

CREATE SCHEMA IF NOT EXISTS reference;
COMMENT ON SCHEMA reference IS 'Reference data - boundaries, streets, parcels';

-- =====================================================
-- REFERENCE DATA TABLES (We'll populate these first)
-- =====================================================

-- NYC Borough boundaries
CREATE TABLE reference.boroughs (
    borough_id SERIAL PRIMARY KEY,
    borough_name VARCHAR(50) NOT NULL,
    borough_code CHAR(2),
    population INTEGER,
    area_sq_mi NUMERIC(10,2),
    geom GEOMETRY(MULTIPOLYGON, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_boroughs_geom ON reference.boroughs USING GIST(geom);
COMMENT ON TABLE reference.boroughs IS 'NYC borough boundaries for geographic reference';

-- Census block groups (demographic analysis unit)
CREATE TABLE reference.census_block_groups (
    geoid VARCHAR(12) PRIMARY KEY,
    borough_name VARCHAR(50),
    total_population INTEGER,
    median_income INTEGER,
    total_households INTEGER,
    households_with_broadband INTEGER,
    geom GEOMETRY(MULTIPOLYGON, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_census_geom ON reference.census_block_groups USING GIST(geom);
COMMENT ON TABLE reference.census_block_groups IS 'Census block groups with demographic data';

-- =====================================================
-- MARKET DATA TABLES
-- =====================================================

-- FCC broadband service availability
CREATE TABLE market.fcc_broadband_coverage (
    coverage_id SERIAL PRIMARY KEY,
    provider_name VARCHAR(100),
    technology_code INTEGER,
    technology_name VARCHAR(50),
    max_download_speed INTEGER,
    max_upload_speed INTEGER,
    block_geoid VARCHAR(15),
    geom GEOMETRY(MULTIPOLYGON, 4326),
    data_date DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_fcc_coverage_geom ON market.fcc_broadband_coverage USING GIST(geom);
CREATE INDEX idx_fcc_provider ON market.fcc_broadband_coverage(provider_name);
COMMENT ON TABLE market.fcc_broadband_coverage IS 'FCC reported broadband service availability by provider';

-- Market opportunity scores (our analysis output)
CREATE TABLE market.opportunity_areas (
    area_id SERIAL PRIMARY KEY,
    area_name VARCHAR(100),
    geoid VARCHAR(12),
    opportunity_score NUMERIC(5,2),
    underserved_households INTEGER,
    median_income INTEGER,
    competitor_count INTEGER,
    estimated_homes_passed INTEGER,
    priority_rank INTEGER,
    geom GEOMETRY(MULTIPOLYGON, 4326),
    analysis_date DATE DEFAULT CURRENT_DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_opportunity_geom ON market.opportunity_areas USING GIST(geom);
CREATE INDEX idx_opportunity_score ON market.opportunity_areas(opportunity_score DESC);
COMMENT ON TABLE market.opportunity_areas IS 'Calculated market opportunity scores for expansion planning';

-- =====================================================
-- INFRASTRUCTURE TABLES (We'll build these in Phase 2)
-- =====================================================

-- Service areas (existing coverage)
CREATE TABLE infrastructure.service_areas (
    service_area_id SERIAL PRIMARY KEY,
    area_name VARCHAR(100),
    service_status VARCHAR(20) CHECK (service_status IN ('active', 'planned', 'construction', 'inactive')),
    homes_passed INTEGER,
    homes_connected INTEGER,
    penetration_rate NUMERIC(5,2),
    deployment_date DATE,
    geom GEOMETRY(MULTIPOLYGON, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_service_areas_geom ON infrastructure.service_areas USING GIST(geom);

-- =====================================================
-- PLANNING TABLES
-- =====================================================

-- Planned expansion areas
CREATE TABLE planning.expansion_candidates (
    candidate_id SERIAL PRIMARY KEY,
    area_name VARCHAR(100),
    priority_tier INTEGER CHECK (priority_tier BETWEEN 1 AND 5),
    estimated_cost NUMERIC(12,2),
    estimated_homes_passed INTEGER,
    estimated_revenue_annual NUMERIC(12,2),
    roi_years NUMERIC(4,2),
    planning_status VARCHAR(50),
    target_build_date DATE,
    geom GEOMETRY(MULTIPOLYGON, 4326),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_expansion_geom ON planning.expansion_candidates USING GIST(geom);

-- =====================================================
-- UTILITY FUNCTIONS
-- =====================================================

-- Function to update the updated_at timestamp
CREATE OR REPLACE FUNCTION update_modified_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply trigger to boroughs table
CREATE TRIGGER update_boroughs_modtime
    BEFORE UPDATE ON reference.boroughs
    FOR EACH ROW
    EXECUTE FUNCTION update_modified_column();

-- =====================================================
-- CREATE ROLES (Security)
-- =====================================================

-- Admin role (full access)
CREATE ROLE gis_admin WITH LOGIN PASSWORD 'change_this_password';
GRANT ALL PRIVILEGES ON DATABASE broadband_gis TO gis_admin;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA infrastructure, customers, planning, market, reference TO gis_admin;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA infrastructure, customers, planning, market, reference TO gis_admin;

-- Analyst role (read-only)
CREATE ROLE gis_analyst WITH LOGIN PASSWORD 'change_this_password';
GRANT CONNECT ON DATABASE broadband_gis TO gis_analyst;
GRANT USAGE ON SCHEMA infrastructure, customers, planning, market, reference TO gis_analyst;
GRANT SELECT ON ALL TABLES IN SCHEMA infrastructure, customers, planning, market, reference TO gis_analyst;

-- =====================================================
-- VERIFICATION QUERIES
-- =====================================================

-- Check PostGIS is working
SELECT PostGIS_Full_Version();

-- List all schemas
SELECT schema_name FROM information_schema.schemata WHERE schema_name NOT LIKE 'pg_%' AND schema_name != 'information_schema';

-- List all tables
SELECT table_schema, table_name 
FROM information_schema.tables 
WHERE table_schema IN ('infrastructure', 'customers', 'planning', 'market', 'reference')
ORDER BY table_schema, table_name;

-- Success message
DO $$
BEGIN
    RAISE NOTICE '✓ Database initialized successfully!';
    RAISE NOTICE '✓ PostGIS enabled';
    RAISE NOTICE '✓ Schemas created: infrastructure, customers, planning, market, reference';
    RAISE NOTICE '✓ Base tables created';
    RAISE NOTICE '→ Next step: Run ETL scripts to populate reference data';
END $$;