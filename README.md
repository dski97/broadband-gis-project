# Broadband GIS Project

A geospatial analysis project for analyzing broadband internet coverage and demographics in New York City using PostgreSQL/PostGIS, Python, and QGIS.

## Project Overview

This project combines geographic information systems (GIS) with broadband market data to analyze internet service coverage patterns across NYC. It integrates data from multiple sources including NYC Open Data, US Census Bureau, and FCC broadband availability data.

## Features

- Geographic data processing for NYC boroughs and census block groups
- Broadband coverage analysis using FCC data
- Census demographic data integration
- PostgreSQL/PostGIS spatial database
- Python ETL pipeline
- SQL-based market analysis
- QGIS visualization support

## Project Structure

```
broadband-gis-project/
├── config/              # Configuration files
├── data/
│   └── raw/            # Downloaded raw data files
├── docs/               # Project documentation
├── notebooks/          # Jupyter notebooks for analysis
├── scripts/
│   ├── 01_database/   # Database setup scripts
│   ├── 02_etl/        # ETL pipeline scripts
│   ├── 03_analysis/   # Analysis scripts
│   └── 04_visualization/ # Visualization scripts
├── sql/               # SQL queries and database initialization
│   ├── init_database.sql
│   └── 01_market_analysis.sql
├── tests/             # Unit tests
├── .gitignore
├── requirements.txt   # Python dependencies
└── README.md
```

## Prerequisites

- Python 3.8+
- PostgreSQL 14+ with PostGIS extension
- QGIS 3.x (for visualization)
- Git

## Installation

### 1. Clone the Repository

```bash
git clone <repository-url>
cd broadband-gis-project
```

### 2. Set Up Python Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On macOS/Linux:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Set Up PostgreSQL Database

```bash
# Create database and enable PostGIS
psql -U postgres

CREATE DATABASE broadband_gis;
\c broadband_gis
CREATE EXTENSION postgis;

# Run initialization script
psql -U postgres -d broadband_gis -f sql/init_database.sql
```

## Usage

### ETL Pipeline

Run the ETL scripts in order:

```bash
# 1. Download initial data from public sources
python scripts/02_etl/01_download_initial_data.py

# 2. Load data into PostgreSQL database
python scripts/02_etl/02_load_to_database.py

# 3. (Optional) Enrich with census demographics
python scripts/02_etl/04_enrich_census_demographics.py
```

### Data Analysis

```bash
# Run SQL analysis queries
psql -U postgres -d broadband_gis -f sql/01_market_analysis.sql

# Generate analysis reports
python scripts/03_analysis/generate_analysis_report.py
```

### Visualization

1. Open QGIS
2. Connect to PostgreSQL database:
   - Host: localhost
   - Port: 5432
   - Database: broadband_gis
   - User: postgres
3. Add layers from the database schemas:
   - `reference.boroughs` - NYC borough boundaries
   - `reference.census_block_groups` - Census geography
   - `market.fcc_broadband_coverage` - Broadband coverage data

## Database Schema

### Schemas

- **reference**: Geographic reference data (boroughs, census block groups)
- **market**: Broadband market data (FCC coverage, providers)
- **analysis**: Derived analysis tables

### Key Tables

- `reference.boroughs` - NYC borough boundaries and population
- `reference.census_block_groups` - Census block group geography and demographics
- `market.fcc_broadband_coverage` - FCC broadband availability data

## Data Sources

1. **NYC Borough Boundaries**
   - Source: NYC Open Data
   - URL: https://data.cityofnewyork.us/

2. **Census Block Groups**
   - Source: US Census Bureau TIGER/Line Shapefiles
   - URL: https://www.census.gov/geographies/mapping-files/time-series/geo/tiger-line-file.html

3. **FCC Broadband Data**
   - Source: FCC National Broadband Map
   - URL: https://broadbandmap.fcc.gov/

## Development

### Running Tests

```bash
pytest tests/
```

### Code Style

This project follows PEP 8 guidelines. Format code using:

```bash
black scripts/
```

## Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/your-feature`)
3. Commit your changes (`git commit -m 'Add some feature'`)
4. Push to the branch (`git push origin feature/your-feature`)
5. Open a Pull Request

## Security and API Keys

**IMPORTANT**: This project uses sensitive credentials that should NEVER be committed to version control.

### Census API Key

To enrich data with Census demographics, you need a free API key:

1. Get your free key at: https://api.census.gov/data/key_signup.html
2. Create a `.env` file in the project root:
   ```bash
   CENSUS_API_KEY=your_actual_key_here
   ```
3. The `.env` file is already in `.gitignore` to prevent accidental commits

### Database Configuration

Default database connection settings are in the ETL scripts:

```python
DB_CONFIG = {
    'host': 'localhost',
    'port': 5432,
    'database': 'broadband_gis',
    'user': 'postgres',
    'password': 'password'  # Change this!
}
```

**Best Practice**: Use environment variables for sensitive credentials:
- Create a `.env` file with: `DB_PASSWORD=your_secure_password`
- Update scripts to read from environment variables
- Never commit passwords or API keys to git

### Files Protected by .gitignore

The following sensitive files are automatically ignored:
- `.env` - Environment variables
- `.env.local` - Local environment overrides
- `config.ini` - Configuration files with secrets
- `secrets.json` - JSON credentials
- `*_api_key.txt` - API key files
- `credentials.json` - Service credentials

## Troubleshooting

### Common Issues

1. **PostgreSQL Connection Error**
   - Ensure PostgreSQL is running
   - Verify database credentials
   - Check that the database exists

2. **PostGIS Extension Missing**
   ```sql
   CREATE EXTENSION postgis;
   ```

3. **Census Data Download Timeout**
   - Census downloads can take 2-3 minutes
   - Increase timeout if needed
   - Try running the script again

4. **QGIS Connection Issues**
   - Verify PostgreSQL accepts connections from localhost
   - Check pg_hba.conf settings
   - Ensure PostGIS extension is installed

## Acknowledgments

- NYC Open Data for borough boundaries
- US Census Bureau for demographic data
- FCC for broadband coverage data
