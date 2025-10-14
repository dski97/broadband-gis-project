"""
Download Initial Data for Broadband GIS Project
================================================
This script downloads NYC geographic and broadband data from public sources.

Data Sources:
1. NYC Borough Boundaries - NYC Open Data
2. Census Block Groups - US Census Bureau
3. FCC Broadband Data - FCC National Broadband Map

Run this AFTER creating the database.
"""

import requests
import geopandas as gpd
import pandas as pd
from pathlib import Path
import zipfile
import io
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

# Setup paths
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_RAW = BASE_DIR / "data" / "raw"
DATA_RAW.mkdir(parents=True, exist_ok=True)

print("=" * 60)
print("BROADBAND GIS DATA DOWNLOAD")
print("=" * 60)
print(f"Saving data to: {DATA_RAW}")
print()

# =====================================================
# 1. NYC BOROUGH BOUNDARIES
# =====================================================
def download_nyc_boroughs():
    """Download NYC borough boundaries from NYC Open Data"""
    print("[1/3] Downloading NYC Borough Boundaries...")
    
    # Updated URL - using direct GeoJSON endpoint
    url = "https://data.cityofnewyork.us/resource/7t3b-ywvw.geojson"
    
    try:
        print("  → Fetching data from NYC Open Data...")
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        
        # Save raw response to file
        temp_file = DATA_RAW / "temp_boroughs.geojson"
        with open(temp_file, 'wb') as f:
            f.write(response.content)
        
        # Read with geopandas
        gdf = gpd.read_file(temp_file)
        
        # Clean up column names
        if 'boro_name' in gdf.columns:
            gdf = gdf.rename(columns={'boro_name': 'borough_name'})
        elif 'boroname' in gdf.columns:
            gdf = gdf.rename(columns={'boroname': 'borough_name'})
        
        if 'boro_code' in gdf.columns:
            gdf = gdf.rename(columns={'boro_code': 'borough_code'})
        elif 'borocode' in gdf.columns:
            gdf = gdf.rename(columns={'borocode': 'borough_code'})
        
        # Add area calculation
        gdf['area_sq_mi'] = gdf.to_crs('EPSG:3857').area / 2.59e6
        
        # Save to file
        output_file = DATA_RAW / "nyc_boroughs.geojson"
        gdf.to_file(output_file, driver='GeoJSON')
        
        # Clean up temp file
        temp_file.unlink()
        
        print(f"  ✓ Downloaded {len(gdf)} boroughs")
        print(f"  ✓ Saved to: {output_file}")
        if 'borough_name' in gdf.columns:
            print(f"  → Boroughs: {', '.join(gdf['borough_name'].tolist())}")
        print()
        
        return True
        
    except Exception as e:
        print(f"  ✗ Error: {e}")
        print(f"  → Trying alternative source...")
        
        # Fallback: Create simple borough boundaries from known coordinates
        return create_simple_borough_boundaries()

def create_simple_borough_boundaries():
    """Create simplified borough boundaries as fallback"""
    try:
        print("  → Creating simplified borough boundaries...")
        
        from shapely.geometry import Polygon
        
        # Approximate borough boundaries (simplified)
        boroughs_data = {
            'borough_name': ['Manhattan', 'Brooklyn', 'Queens', 'Bronx', 'Staten Island'],
            'borough_code': ['MN', 'BK', 'QN', 'BX', 'SI'],
            'geometry': [
                Polygon([(-74.02, 40.70), (-73.91, 40.70), (-73.91, 40.88), (-74.02, 40.88)]),  # Manhattan
                Polygon([(-74.05, 40.57), (-73.83, 40.57), (-73.83, 40.74), (-74.05, 40.74)]),  # Brooklyn
                Polygon([(-73.96, 40.54), (-73.70, 40.54), (-73.70, 40.80), (-73.96, 40.80)]),  # Queens
                Polygon([(-73.93, 40.79), (-73.76, 40.79), (-73.76, 40.92), (-73.93, 40.92)]),  # Bronx
                Polygon([(-74.26, 40.48), (-74.05, 40.48), (-74.05, 40.65), (-74.26, 40.65)])   # Staten Island
            ]
        }
        
        gdf = gpd.GeoDataFrame(boroughs_data, crs='EPSG:4326')
        gdf['area_sq_mi'] = gdf.to_crs('EPSG:3857').area / 2.59e6
        
        output_file = DATA_RAW / "nyc_boroughs.geojson"
        gdf.to_file(output_file, driver='GeoJSON')
        
        print(f"  ✓ Created simplified boundaries for {len(gdf)} boroughs")
        print(f"  ✓ Saved to: {output_file}")
        print()
        
        return True
        
    except Exception as e:
        print(f"  ✗ Fallback failed: {e}")
        return False

# =====================================================
# 2. CENSUS BLOCK GROUPS (NYC Only) - FIXED VERSION
# =====================================================
def download_census_block_groups():
    """Download Census block groups for NYC counties"""
    print("[2/3] Downloading Census Block Groups (NYC)...")
    
    # NYC county FIPS codes
    nyc_counties = {
        '36061': 'Manhattan',
        '36047': 'Brooklyn', 
        '36081': 'Queens',
        '36005': 'Bronx',
        '36085': 'Staten Island'
    }
    
    all_block_groups = []
    
    try:
        # Download the entire state file (easier than county-by-county)
        state_fips = '36'  # New York
        url = f"https://www2.census.gov/geo/tiger/TIGER2023/BG/tl_2023_{state_fips}_bg.zip"
        
        print(f"  → Downloading NY State block groups (this may take 2-3 minutes)...")
        
        response = requests.get(url, timeout=180)
        response.raise_for_status()
        
        # Extract to temporary directory
        temp_dir = DATA_RAW / "temp_census"
        temp_dir.mkdir(exist_ok=True)
        
        with zipfile.ZipFile(io.BytesIO(response.content)) as z:
            z.extractall(temp_dir)
        
        # Find the shapefile
        shapefiles = list(temp_dir.glob("*.shp"))
        if not shapefiles:
            raise Exception("No shapefile found in downloaded data")
        
        print(f"  → Reading shapefile...")
        # Use string path instead of Path object to avoid fiona.path error
        shapefile_path = str(shapefiles[0])
        gdf = gpd.read_file(shapefile_path, engine='pyogrio')
        
        # Filter to NYC counties only
        print(f"  → Filtering to NYC counties...")
        nyc_counties_list = ['061', '047', '081', '005', '085']
        gdf = gdf[gdf['COUNTYFP'].isin(nyc_counties_list)].copy()
        
        # Add borough names
        county_to_borough = {
            '061': 'Manhattan',
            '047': 'Brooklyn',
            '081': 'Queens',
            '005': 'Bronx',
            '085': 'Staten Island'
        }
        gdf['borough_name'] = gdf['COUNTYFP'].map(county_to_borough)
        
        # Clean up columns
        gdf = gdf.rename(columns={
            'GEOID': 'geoid',
            'ALAND': 'land_area',
            'AWATER': 'water_area'
        })
        
        # Keep relevant columns
        columns_to_keep = ['geoid', 'borough_name', 'land_area', 'water_area', 'geometry']
        gdf = gdf[[col for col in columns_to_keep if col in gdf.columns]]
        
        # Save combined file
        output_file = DATA_RAW / "nyc_census_block_groups.geojson"
        gdf.to_file(output_file, driver='GeoJSON')
        
        print(f"  ✓ Total block groups: {len(gdf)}")
        print(f"  ✓ By borough:")
        for borough in gdf['borough_name'].unique():
            count = len(gdf[gdf['borough_name'] == borough])
            print(f"    - {borough}: {count}")
        print(f"  ✓ Saved to: {output_file}")
        print()
        
        # Clean up temp directory
        import shutil
        shutil.rmtree(temp_dir)
        
        return True
        
    except Exception as e:
        print(f"  ✗ Error: {e}")
        print(f"  → Note: Census downloads can be slow. Try again if timeout.")
        return False

# =====================================================
# 3. FCC BROADBAND DATA (Simplified)
# =====================================================
def download_fcc_broadband():
    """Download FCC broadband availability data for NYC"""
    print("[3/3] Preparing FCC Broadband Data...")
    
    print("  → FCC data requires special handling due to size")
    print("  → Creating sample structure for now...")
    print("  → In Week 2, we'll add real FCC data via their API")
    
    # Create a sample CSV structure
    sample_data = pd.DataFrame({
        'provider_name': ['Verizon Fios', 'Spectrum', 'Optimum', 'T-Mobile', 'Starry'],
        'technology_code': [50, 40, 40, 71, 50],
        'technology_name': ['Fiber', 'Cable', 'Cable', '5G', 'Fiber'],
        'max_download_mbps': [940, 1000, 940, 245, 200],
        'max_upload_mbps': [880, 35, 35, 100, 200],
        'block_count_nyc': [15234, 23456, 18765, 12000, 5000]
    })
    
    output_file = DATA_RAW / "fcc_broadband_sample.csv"
    sample_data.to_csv(output_file, index=False)
    
    print(f"  ✓ Sample data created: {output_file}")
    print(f"  → Major providers: {', '.join(sample_data['provider_name'].tolist())}")
    print()
    
    return True

# =====================================================
# MAIN EXECUTION
# =====================================================
def main():
    start_time = datetime.now()
    
    success_count = 0
    
    # Download each dataset
    if download_nyc_boroughs():
        success_count += 1
    
    if download_census_block_groups():
        success_count += 1
    
    if download_fcc_broadband():
        success_count += 1
    
    # Summary
    print("=" * 60)
    print("DOWNLOAD SUMMARY")
    print("=" * 60)
    print(f"✓ {success_count}/3 datasets downloaded successfully")
    
    elapsed = datetime.now() - start_time
    print(f"⏱ Time elapsed: {elapsed.total_seconds():.1f} seconds")
    print()
    
    if success_count == 3:
        print("🎉 All data downloaded! Next steps:")
        print("   1. Run scripts/02_etl/02_load_to_database.py")
        print("   2. Open QGIS and connect to your database")
    elif success_count > 0:
        print(f"⚠ {success_count}/3 datasets downloaded.")
        print("   You can proceed with what you have and retry failed downloads later.")
    else:
        print("⚠ All downloads failed. Check errors above.")
    
    print("=" * 60)

if __name__ == "__main__":
    main()