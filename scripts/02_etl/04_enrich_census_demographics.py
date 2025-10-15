"""
Enrich Census Block Groups with Demographic Data
=================================================
Downloads demographic data from Census API and updates the database.

Data Retrieved:
- Total population
- Median household income
- Total households
- Households with broadband internet

Census API Documentation:
https://www.census.gov/data/developers/data-sets/acs-5year.html
"""

import requests
import pandas as pd
from pathlib import Path
from sqlalchemy import create_engine, text
import sys
from datetime import datetime
import time

# Setup
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# Database connection
DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'broadband_gis',
    'user': 'postgres',
    'password': 'password'
}

# Census API configuration
CENSUS_API_KEY = "cf0b1ba60dae9be7be89bb470d5788ed8c4877c5" # Replace with your key from api.census.gov
CENSUS_YEAR = "2022"  # Using 2022 ACS 5-year estimates

print("=" * 70)
print("CENSUS DEMOGRAPHIC DATA ENRICHMENT")
print("=" * 70)
print(f"Target: reference.census_block_groups table")
print(f"Source: US Census Bureau ACS {CENSUS_YEAR} 5-Year Estimates")
print()

# =====================================================
# CONNECT TO DATABASE
# =====================================================
def create_db_connection():
    """Create SQLAlchemy engine"""
    try:
        connection_string = (
            f"postgresql://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
            f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
        )
        engine = create_engine(connection_string)
        
        with engine.connect() as conn:
            result = conn.execute(text("SELECT version();"))
            print(f"✓ Connected to PostgreSQL")
            print()
        
        return engine
        
    except Exception as e:
        print(f"✗ Database connection failed: {e}")
        sys.exit(1)

# =====================================================
# GET BLOCK GROUP IDS FROM DATABASE
# =====================================================
def get_block_group_ids(engine):
    """Get all GEOIDs from the database"""
    print("[Step 1/4] Retrieving block group IDs from database...")
    
    try:
        query = text("SELECT geoid, borough_name FROM reference.census_block_groups ORDER BY geoid;")
        
        with engine.connect() as conn:
            result = conn.execute(query)
            rows = result.fetchall()
        
        df = pd.DataFrame(rows, columns=['geoid', 'borough_name'])
        
        print(f"  ✓ Found {len(df)} block groups in database")
        print(f"  → Sample GEOIDs: {df['geoid'].head(3).tolist()}")
        print()
        
        return df
        
    except Exception as e:
        print(f"  ✗ Error: {e}")
        sys.exit(1)

# =====================================================
# DOWNLOAD CENSUS DATA
# =====================================================
def download_census_data(geoid_df):
    """Download demographic data from Census API"""
    print("[Step 2/4] Downloading demographic data from Census API...")
    
    if CENSUS_API_KEY == "YOUR_API_KEY_HERE":
        print("  ✗ ERROR: Please add your Census API key to the script!")
        print("  → Get a free key at: https://api.census.gov/data/key_signup.html")
        print("  → Then update CENSUS_API_KEY variable in this script")
        sys.exit(1)
    
    # NYC county codes
    counties = {
        '005': 'Bronx',
        '047': 'Brooklyn',
        '061': 'Manhattan',
        '081': 'Queens',
        '085': 'Staten Island'
    }
    
    all_data = []
    
    # Census variables we want:
    # B01003_001E = Total Population
    # B19013_001E = Median Household Income
    # B25001_001E = Total Housing Units
    # B28002_004E = Households with broadband
    
    variables = "B01003_001E,B19013_001E,B25001_001E,B28002_004E"
    
    for county_code, county_name in counties.items():
        print(f"  → Downloading {county_name}...")
        
        url = (
            f"https://api.census.gov/data/{CENSUS_YEAR}/acs/acs5"
            f"?get=NAME,{variables}"
            f"&for=block%20group:*"
            f"&in=state:36+county:{county_code}+tract:*"
            f"&key={CENSUS_API_KEY}"
        )
        
        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            
            data = response.json()
            
            # First row is headers
            headers = data[0]
            rows = data[1:]
            
            # Convert to dataframe
            county_df = pd.DataFrame(rows, columns=headers)
            
            # Create GEOID (state + county + tract + block group)
            county_df['geoid'] = (
                county_df['state'] + 
                county_df['county'] + 
                county_df['tract'] + 
                county_df['block group']
            )
            
            all_data.append(county_df)
            print(f"    ✓ {len(county_df)} block groups")
            
            # Be nice to the API
            time.sleep(0.5)
            
        except Exception as e:
            print(f"    ✗ Error: {e}")
            continue
    
    if not all_data:
        print("  ✗ No data downloaded!")
        sys.exit(1)
    
    # Combine all counties
    combined_df = pd.concat(all_data, ignore_index=True)
    
    # Rename columns
    combined_df = combined_df.rename(columns={
        'B01003_001E': 'total_population',
        'B19013_001E': 'median_income',
        'B25001_001E': 'total_households',
        'B28002_004E': 'households_with_broadband'
    })
    
    # Convert to numeric (Census returns strings and sometimes negative error codes)
    for col in ['total_population', 'median_income', 'total_households', 'households_with_broadband']:
        combined_df[col] = pd.to_numeric(combined_df[col], errors='coerce')
    
    # Filter out invalid values (negative numbers are Census error codes)
    # Median income should be positive
    combined_df.loc[combined_df['median_income'] < 0, 'median_income'] = None
    combined_df.loc[combined_df['total_population'] < 0, 'total_population'] = None
    combined_df.loc[combined_df['total_households'] < 0, 'total_households'] = None
    combined_df.loc[combined_df['households_with_broadband'] < 0, 'households_with_broadband'] = None
    
    # Keep only needed columns
    combined_df = combined_df[['geoid', 'total_population', 'median_income', 
                                'total_households', 'households_with_broadband']]
    
    print(f"\n  ✓ Total records downloaded: {len(combined_df)}")
    print(f"  → Columns: {list(combined_df.columns)}")
    print()
    
    return combined_df

# =====================================================
# UPDATE DATABASE
# =====================================================
def update_database(engine, census_data):
    """Update census_block_groups table with demographic data"""
    print("[Step 3/4] Updating database with demographic data...")
    
    try:
        update_count = 0
        
        with engine.connect() as conn:
            for _, row in census_data.iterrows():
                # Skip if all demographic values are null
                if pd.isna(row['total_population']):
                    continue
                
                # Build UPDATE query
                update_query = text("""
                    UPDATE reference.census_block_groups
                    SET 
                        total_population = :pop,
                        median_income = :income,
                        total_households = :households,
                        households_with_broadband = :broadband
                    WHERE geoid = :geoid
                """)
                
                conn.execute(update_query, {
                    'pop': int(row['total_population']) if pd.notna(row['total_population']) else None,
                    'income': int(row['median_income']) if pd.notna(row['median_income']) else None,
                    'households': int(row['total_households']) if pd.notna(row['total_households']) else None,
                    'broadband': int(row['households_with_broadband']) if pd.notna(row['households_with_broadband']) else None,
                    'geoid': row['geoid']
                })
                
                update_count += 1
                
                # Progress indicator
                if update_count % 500 == 0:
                    print(f"    → Updated {update_count} records...")
            
            conn.commit()
        
        print(f"  ✓ Updated {update_count} block groups with demographic data")
        print()
        
        return update_count
        
    except Exception as e:
        print(f"  ✗ Error updating database: {e}")
        import traceback
        traceback.print_exc()
        return 0

# =====================================================
# VERIFY DATA
# =====================================================
def verify_data(engine):
    """Verify the data was loaded correctly"""
    print("[Step 4/4] Verifying data quality...")
    
    try:
        with engine.connect() as conn:
            # Check how many records have data
            result = conn.execute(text("""
                SELECT 
                    COUNT(*) as total,
                    COUNT(total_population) as with_population,
                    COUNT(median_income) as with_income,
                    AVG(total_population) as avg_pop,
                    AVG(median_income) as avg_income
                FROM reference.census_block_groups
            """))
            
            stats = result.fetchone()
            
            print(f"  ✓ Total block groups: {stats[0]}")
            print(f"  ✓ With population data: {stats[1]} ({stats[1]/stats[0]*100:.1f}%)")
            print(f"  ✓ With income data: {stats[2]} ({stats[2]/stats[0]*100:.1f}%)")
            print(f"  → Average population: {stats[3]:.0f} people")
            print(f"  → Average median income: ${stats[4]:,.0f}")
            print()
            
            # Show sample data
            result = conn.execute(text("""
                SELECT geoid, borough_name, total_population, median_income
                FROM reference.census_block_groups
                WHERE total_population IS NOT NULL
                ORDER BY total_population DESC
                LIMIT 5
            """))
            
            print("  Top 5 most populous block groups:")
            for row in result:
                print(f"    - {row[1]}: {row[2]:,} people, ${row[3]:,} median income")
            print()
        
        return True
        
    except Exception as e:
        print(f"  ✗ Verification failed: {e}")
        return False

# =====================================================
# MAIN
# =====================================================
def main():
    start_time = datetime.now()
    
    # Connect to database
    engine = create_db_connection()
    
    # Get existing block group IDs
    geoid_df = get_block_group_ids(engine)
    
    # Download Census data
    census_data = download_census_data(geoid_df)
    
    # Update database
    updated_count = update_database(engine, census_data)
    
    # Verify
    verify_data(engine)
    
    # Summary
    print("=" * 70)
    print("ENRICHMENT COMPLETE")
    print("=" * 70)
    
    elapsed = datetime.now() - start_time
    print(f"⏱ Time elapsed: {elapsed.total_seconds():.1f} seconds")
    print(f"✓ {updated_count} block groups enriched with demographic data")
    print()
    print("Next steps:")
    print("  1. Run spatial analysis queries")
    print("  2. Create analysis notebook")
    print("  3. Generate market opportunity reports")
    print("=" * 70)
    
    engine.dispose()

if __name__ == "__main__":
    main()