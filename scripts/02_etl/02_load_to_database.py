"""
Load Downloaded Data into PostgreSQL Database
==============================================
This script loads the GeoJSON and CSV files into the PostgreSQL database.

Prerequisites:
- Database 'broadband_gis' must exist
- Data files must be in data/raw/

Tables populated:
- reference.boroughs
- market.fcc_broadband_coverage (sample data)
"""

import geopandas as gpd
import pandas as pd
from pathlib import Path
from sqlalchemy import create_engine, text
import sys
from datetime import datetime

# Setup paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_RAW = BASE_DIR / "data" / "raw"

# Database connection settings
DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'broadband_gis',
    'user': 'postgres',
    'password': 'password'
}

print("=" * 60)
print("LOAD DATA TO POSTGRESQL DATABASE")
print("=" * 60)
print(f"Database: {DB_CONFIG['database']}")
print(f"Data source: {DATA_RAW}")
print()

# =====================================================
# CREATE DATABASE CONNECTION
# =====================================================
def create_db_connection():
    """Create SQLAlchemy engine for database connection"""
    try:
        connection_string = (
            f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
            f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
        )
        engine = create_engine(connection_string)
        
        # Test connection
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version();"))
            print(f"✓ Connected to PostgreSQL")
            print()
        
        return engine
        
    except Exception as e:
        print(f"✗ Database connection failed: {e}")
        print()
        print("Troubleshooting:")
        print("1. Make sure PostgreSQL is running")
        print("2. Check your password in DB_CONFIG")
        print("3. Verify database 'broadband_gis' exists")
        sys.exit(1)

# =====================================================
# 1. LOAD NYC BOROUGHS
# =====================================================
def load_boroughs(engine):
    """Load NYC borough boundaries into reference.boroughs table"""
    print("[1/2] Loading NYC Boroughs...")
    
    borough_file = DATA_RAW / "nyc_boroughs.geojson"
    
    if not borough_file.exists():
        print(f"  ✗ File not found: {borough_file}")
        return False
    
    try:
        # Read GeoJSON using pyogrio engine (avoids fiona.path error)
        print(f"  → Reading {borough_file.name}...")
        gdf = gpd.read_file(str(borough_file), engine='pyogrio')
        
        # Ensure we have the right column names
        if 'borough_name' not in gdf.columns and 'boro_name' in gdf.columns:
            gdf = gdf.rename(columns={'boro_name': 'borough_name'})
        
        # Add population estimates (sample data for now)
        population_data = {
            'Manhattan': 1694251,
            'Brooklyn': 2736074,
            'Queens': 2405464,
            'Bronx': 1472654,
            'Staten Island': 495747
        }
        
        if 'population' not in gdf.columns:
            gdf['population'] = gdf['borough_name'].map(population_data)
        
        # Ensure geometry is in EPSG:4326 (WGS84)
        if gdf.crs is None:
            gdf = gdf.set_crs('EPSG:4326')
        elif gdf.crs.to_epsg() != 4326:
            gdf = gdf.to_crs('EPSG:4326')
        
        # Select and rename columns to match database schema
        columns_mapping = {
            'borough_name': 'borough_name',
            'borough_code': 'borough_code',
            'population': 'population',
            'area_sq_mi': 'area_sq_mi',
            'geometry': 'geometry'
        }
        
        # Keep only columns that exist
        existing_cols = [col for col in columns_mapping.keys() if col in gdf.columns]
        gdf_to_load = gdf[existing_cols].copy()
        gdf_to_load = gdf_to_load.rename(columns=columns_mapping)
        
        # Set geometry column name to 'geom' to match database
        gdf_to_load = gdf_to_load.rename_geometry('geom')
        
        # Load to database
        print(f"  → Loading {len(gdf_to_load)} boroughs to database...")
        
        # Clear existing data first
        with engine.connect() as conn:
            conn.execute(text("TRUNCATE TABLE reference.boroughs CASCADE;"))
            conn.commit()
        
        # Load new data
        gdf_to_load.to_postgis(
            name='boroughs',
            con=engine,
            schema='reference',
            if_exists='append',
            index=False
        )
        
        print(f"  ✓ Loaded {len(gdf_to_load)} boroughs successfully")
        print(f"  → Boroughs: {', '.join(gdf_to_load['borough_name'].tolist())}")
        print()
        
        return True
        
    except Exception as e:
        print(f"  ✗ Error loading boroughs: {e}")
        import traceback
        traceback.print_exc()
        return False

# =====================================================
# 2. LOAD CENSUS BLOCK GROUPS
# =====================================================
def load_census_block_groups(engine):
    """Load Census block groups into reference.census_block_groups table"""
    print("[2/3] Loading Census Block Groups...")
    
    census_file = DATA_RAW / "nyc_census_block_groups.geojson"
    
    if not census_file.exists():
        print(f"  ✗ File not found: {census_file}")
        return False
    
    try:
        # Read GeoJSON using pyogrio engine
        print(f"  → Reading {census_file.name}...")
        gdf = gpd.read_file(str(census_file), engine='pyogrio')
        
        # Ensure geometry is in EPSG:4326
        if gdf.crs is None:
            gdf = gdf.set_crs('EPSG:4326')
        elif gdf.crs.to_epsg() != 4326:
            gdf = gdf.to_crs('EPSG:4326')
        
        # Keep only columns that exist in the database
        # Database columns: geoid, borough_name, total_population, median_income, 
        #                   total_households, households_with_broadband, geom
        db_columns = ['geoid', 'borough_name', 'geometry']
        
        # Filter to columns that exist in the dataframe
        columns_to_keep = [col for col in db_columns if col in gdf.columns]
        gdf = gdf[columns_to_keep].copy()
        
        # Rename geometry column to match database
        gdf = gdf.rename_geometry('geom')
        
        # Load to database
        print(f"  → Loading {len(gdf)} block groups to database...")
        
        # Clear existing data first
        with engine.connect() as conn:
            conn.execute(text("TRUNCATE TABLE reference.census_block_groups CASCADE;"))
            conn.commit()
        
        # Load new data
        gdf.to_postgis(
            name='census_block_groups',
            con=engine,
            schema='reference',
            if_exists='append',
            index=False
        )
        
        print(f"  ✓ Loaded {len(gdf)} block groups successfully")
        
        # Show breakdown by borough
        borough_counts = gdf['borough_name'].value_counts()
        print(f"  → By borough:")
        for borough, count in borough_counts.items():
            print(f"    - {borough}: {count}")
        print()
        
        return True
        
    except Exception as e:
        print(f"  ✗ Error loading census block groups: {e}")
        import traceback
        traceback.print_exc()
        return False

# =====================================================
# 3. LOAD FCC BROADBAND DATA (Sample)
# =====================================================
def load_fcc_data(engine):
    """Load sample FCC broadband data"""
    print("[3/3] Loading FCC Broadband Sample Data...")
    
    fcc_file = DATA_RAW / "fcc_broadband_sample.csv"
    
    if not fcc_file.exists():
        print(f"  ✗ File not found: {fcc_file}")
        return False
    
    try:
        # Read CSV
        print(f"  → Reading {fcc_file.name}...")
        df = pd.read_csv(fcc_file)
        
        # Map CSV columns to database columns
        df = df.rename(columns={
            'max_download_mbps': 'max_download_speed',
            'max_upload_mbps': 'max_upload_speed'
        })
        
        # Drop columns not in database
        df = df.drop(columns=['block_count_nyc'], errors='ignore')
        
        # Add data_date
        df['data_date'] = datetime.now().date()
        
        # Load to database (this table doesn't have geometry, so use regular pandas)
        print(f"  → Loading {len(df)} provider records to database...")
        
        # Clear existing data
        with engine.connect() as conn:
            conn.execute(text("DELETE FROM market.fcc_broadband_coverage;"))
            conn.commit()
        
        # Load new data
        df.to_sql(
            name='fcc_broadband_coverage',
            con=engine,
            schema='market',
            if_exists='append',
            index=False,
            method='multi'
        )
        
        print(f"  ✓ Loaded {len(df)} broadband provider records")
        print(f"  → Providers: {', '.join(df['provider_name'].tolist())}")
        print()
        
        return True
        
    except Exception as e:
        print(f"  ✗ Error loading FCC data: {e}")
        import traceback
        traceback.print_exc()
        return False

# =====================================================
# VERIFICATION QUERIES
# =====================================================
def verify_data(engine):
    """Run verification queries to confirm data loaded correctly"""
    print("=" * 60)
    print("DATA VERIFICATION")
    print("=" * 60)
    
    try:
        with engine.connect() as conn:
            # Check boroughs
            result = conn.execute(text(
                "SELECT borough_name, population, ROUND(area_sq_mi::numeric, 2) as area "
                "FROM reference.boroughs ORDER BY borough_name;"
            ))
            boroughs = result.fetchall()
            
            print("✓ Boroughs in database:")
            for row in boroughs:
                print(f"  - {row[0]}: Pop={row[1]:,}, Area={row[2]} sq mi")
            print()
            
            # Check census block groups
            result = conn.execute(text(
                "SELECT borough_name, COUNT(*) as count "
                "FROM reference.census_block_groups "
                "GROUP BY borough_name ORDER BY borough_name;"
            ))
            census_counts = result.fetchall()
            
            print("✓ Census block groups by borough:")
            for row in census_counts:
                print(f"  - {row[0]}: {row[1]} block groups")
            print()
            
            # Check FCC data
            result = conn.execute(text(
                "SELECT COUNT(*) FROM market.fcc_broadband_coverage;"
            ))
            fcc_count = result.fetchone()[0]
            print(f"✓ FCC broadband records: {fcc_count}")
            print()
            
            # Spatial query test
            result = conn.execute(text(
                "SELECT borough_name, ST_AsText(ST_Centroid(geom)) as centroid "
                "FROM reference.boroughs WHERE borough_name = 'Manhattan';"
            ))
            manhattan = result.fetchone()
            if manhattan:
                print(f"✓ Spatial functions working!")
                print(f"  - Manhattan centroid: {manhattan[1]}")
            print()
            
        return True
        
    except Exception as e:
        print(f"✗ Verification failed: {e}")
        return False

# =====================================================
# MAIN EXECUTION
# =====================================================
def main():
    start_time = datetime.now()
    
    # Create database connection
    engine = create_db_connection()
    
    success_count = 0
    
    # Load each dataset
    if load_boroughs(engine):
        success_count += 1
    
    if load_census_block_groups(engine):
        success_count += 1
    
    if load_fcc_data(engine):
        success_count += 1
    
    # Verify data
    print()
    verify_data(engine)
    
    # Summary
    print("=" * 60)
    print("LOAD SUMMARY")
    print("=" * 60)
    print(f"✓ {success_count}/3 datasets loaded successfully")
    
    elapsed = datetime.now() - start_time
    print(f"⏱ Time elapsed: {elapsed.total_seconds():.1f} seconds")
    print()
    
    if success_count == 3:
        print("🎉 All data loaded! Next steps:")
        print("   1. Open QGIS")
        print("   2. Connect to your PostgreSQL database")
        print("   3. View your NYC borough map!")
    else:
        print("⚠ Some data failed to load. Check errors above.")
    
    print("=" * 60)
    
    engine.dispose()

if __name__ == "__main__":
    main()