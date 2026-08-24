import duckdb
import pandas as pd

db_path = "data/crop_data.duckdb"
con = duckdb.connect(db_path)

# Load the override CSV
override_df = pd.read_csv("data/soil_overrides.csv")

# Upsert into soil_data table
con.execute("""
CREATE TABLE IF NOT EXISTS soil_data (
    region_id VARCHAR,
    ph DOUBLE,
    clay_pct DOUBLE,
    sand_pct DOUBLE,
    organic_carbon_pct DOUBLE,
    texture VARCHAR
)
""")

con.execute("DELETE FROM soil_data WHERE region_id = 'C'")
con.execute("""
    INSERT INTO soil_data 
    SELECT region_id, ph, clay_pct, sand_pct, organic_carbon_pct, texture 
    FROM override_df
""")

print("✅ Region C soil data loaded:")
print(con.sql("SELECT * FROM soil_data WHERE region_id = 'C'"))
con.close()
