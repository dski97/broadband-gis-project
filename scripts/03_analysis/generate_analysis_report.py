"""
NYC Broadband Market Analysis Report Generator
===============================================
Generates analysis charts and exports top expansion targets
"""

import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from sqlalchemy import create_engine, text
from pathlib import Path

# Setup
BASE_DIR = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE_DIR / "data" / "outputs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Set style
plt.style.use('seaborn-v0_8-darkgrid')
sns.set_palette("husl")

print("=" * 70)
print("NYC BROADBAND MARKET ANALYSIS")
print("=" * 70)
print()

# Connect to database
engine = create_engine('postgresql://postgres:password@localhost:5432/broadband_gis')

with engine.connect() as conn:
    result = conn.execute(text("SELECT COUNT(*) FROM reference.census_block_groups"))
    count = result.scalar()
    print(f"✓ Connected to database")
    print(f"✓ Census block groups: {count:,}")
    print()

# =====================================================
# 1. BOROUGH SUMMARY
# =====================================================
print("[1/4] Analyzing borough demographics...")

query = """
SELECT 
    b.borough_name,
    COUNT(c.geoid) as block_groups,
    SUM(c.total_population) as total_population,
    ROUND(AVG(c.median_income)) as avg_median_income,
    SUM(c.total_households) as total_households,
    ROUND(
        (SUM(c.households_with_broadband)::numeric / 
         NULLIF(SUM(c.total_households), 0) * 100), 
        2
    ) as broadband_adoption_pct
FROM 
    reference.boroughs b
LEFT JOIN 
    reference.census_block_groups c 
    ON ST_Within(ST_Centroid(c.geom), b.geom)
WHERE 
    c.total_population IS NOT NULL
    AND c.median_income IS NOT NULL
GROUP BY 
    b.borough_name
ORDER BY 
    total_population DESC;
"""

df_boroughs = pd.read_sql(query, engine)

print(f"  ✓ Analyzed {len(df_boroughs)} boroughs")
print()

# Chart 1: Population and Income
fig, axes = plt.subplots(1, 2, figsize=(15, 5))

df_boroughs.plot(kind='barh', x='borough_name', y='total_population', 
                 ax=axes[0], legend=False, color='steelblue')
axes[0].set_title('Total Population by Borough', fontsize=14, fontweight='bold')
axes[0].set_xlabel('Population')
axes[0].set_ylabel('')

df_boroughs.plot(kind='barh', x='borough_name', y='avg_median_income', 
                 ax=axes[1], legend=False, color='coral')
axes[1].set_title('Average Median Income by Borough', fontsize=14, fontweight='bold')
axes[1].set_xlabel('Median Income ($)')
axes[1].set_ylabel('')

plt.tight_layout()
plt.savefig(OUTPUT_DIR / 'borough_demographics.png', dpi=300, bbox_inches='tight')
plt.close()

print(f"  ✓ Chart saved: borough_demographics.png")

# Chart 2: Broadband Adoption
fig, ax = plt.subplots(figsize=(10, 6))

df_boroughs_sorted = df_boroughs.sort_values('broadband_adoption_pct')
colors = ['#d62728' if x < 75 else '#2ca02c' if x > 85 else '#ff7f0e' 
          for x in df_boroughs_sorted['broadband_adoption_pct']]

df_boroughs_sorted.plot(kind='barh', x='borough_name', y='broadband_adoption_pct', 
                        ax=ax, legend=False, color=colors)
ax.set_title('Broadband Adoption Rate by Borough', fontsize=16, fontweight='bold')
ax.set_xlabel('Adoption Rate (%)', fontsize=12)
ax.set_ylabel('')
ax.axvline(x=80, color='gray', linestyle='--', alpha=0.5, label='80% Target')
ax.legend()

for i, v in enumerate(df_boroughs_sorted['broadband_adoption_pct']):
    ax.text(v + 1, i, f"{v:.1f}%", va='center')

plt.tight_layout()
plt.savefig(OUTPUT_DIR / 'broadband_adoption.png', dpi=300, bbox_inches='tight')
plt.close()

print(f"  ✓ Chart saved: broadband_adoption.png")
print()

# =====================================================
# 2. MARKET OPPORTUNITY
# =====================================================
print("[2/4] Analyzing market opportunities...")

query = """
SELECT 
    borough_name,
    COUNT(*) as opportunity_areas,
    ROUND(AVG(opportunity_score), 2) as avg_opportunity_score,
    ROUND(MAX(opportunity_score), 2) as max_opportunity_score
FROM market.v_expansion_opportunities
GROUP BY borough_name
ORDER BY avg_opportunity_score DESC;
"""

df_opportunity = pd.read_sql(query, engine)

print(f"  ✓ Found {df_opportunity['opportunity_areas'].sum():,} total opportunity areas")
print()

# Chart 3: Market Opportunity
fig, axes = plt.subplots(1, 2, figsize=(15, 5))

df_opportunity.plot(kind='bar', x='borough_name', y='opportunity_areas', 
                    ax=axes[0], legend=False, color='mediumseagreen')
axes[0].set_title('Number of Target Areas by Borough', fontsize=14, fontweight='bold')
axes[0].set_xlabel('')
axes[0].set_ylabel('Number of Block Groups')
axes[0].tick_params(axis='x', rotation=45)

df_opportunity.plot(kind='bar', x='borough_name', y='avg_opportunity_score', 
                    ax=axes[1], legend=False, color='mediumpurple')
axes[1].set_title('Average Opportunity Score by Borough', fontsize=14, fontweight='bold')
axes[1].set_xlabel('')
axes[1].set_ylabel('Opportunity Score')
axes[1].tick_params(axis='x', rotation=45)

plt.tight_layout()
plt.savefig(OUTPUT_DIR / 'market_opportunity.png', dpi=300, bbox_inches='tight')
plt.close()

print(f"  ✓ Chart saved: market_opportunity.png")
print()

# =====================================================
# 3. TOP 20 EXPANSION TARGETS
# =====================================================
print("[3/4] Identifying top expansion targets...")

query = """
SELECT 
    geoid,
    borough_name,
    total_population,
    median_income,
    total_households,
    households_with_broadband,
    broadband_adoption_pct,
    opportunity_score
FROM market.v_expansion_opportunities
ORDER BY opportunity_score DESC
LIMIT 20;
"""

df_top20 = pd.read_sql(query, engine)

# Export to CSV
df_top20.to_csv(OUTPUT_DIR / 'top_20_expansion_targets.csv', index=False)

print(f"  ✓ Top 20 targets exported to CSV")
print(f"\n  Borough distribution:")
print(df_top20['borough_name'].value_counts().to_string())
print(f"\n  Total addressable households: {df_top20['total_households'].sum():,.0f}")
print(f"  Average median income: ${df_top20['median_income'].mean():,.0f}")
print()

# =====================================================
# 4. SUMMARY REPORT
# =====================================================
print("[4/4] Generating summary report...")

summary = f"""
NYC BROADBAND MARKET EXPANSION ANALYSIS
=======================================

BOROUGH SUMMARY:
{df_boroughs.to_string(index=False)}

MARKET OPPORTUNITY BY BOROUGH:
{df_opportunity.to_string(index=False)}

TOP 3 EXPANSION TARGETS:
{df_top20[['geoid', 'borough_name', 'median_income', 'opportunity_score']].head(3).to_string(index=False)}

STRATEGIC RECOMMENDATIONS:
1. Manhattan: Highest opportunity scores - target affluent underserved areas
2. Queens: Largest market - 2,731 expansion opportunities
3. Brooklyn: Strong secondary market with 2,443 target areas

NEXT STEPS:
- Conduct site surveys of top 20 target areas
- Assess infrastructure requirements and costs
- Develop detailed ROI models for Phase 1
"""

with open(OUTPUT_DIR / 'analysis_summary.txt', 'w') as f:
    f.write(summary)

print(f"  ✓ Summary report saved: analysis_summary.txt")
print()

print("=" * 70)
print("ANALYSIS COMPLETE")
print("=" * 70)
print(f"\nOutputs saved to: {OUTPUT_DIR}")
print("\nFiles generated:")
print("  1. borough_demographics.png")
print("  2. broadband_adoption.png")
print("  3. market_opportunity.png")
print("  4. top_20_expansion_targets.csv")
print("  5. analysis_summary.txt")
print()
print("✓ Week 3 analysis complete!")
print("=" * 70)

engine.dispose()