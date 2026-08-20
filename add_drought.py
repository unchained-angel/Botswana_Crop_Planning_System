import duckdb

con = duckdb.connect("data/crop_data.duckdb")

# Add the new column
con.execute("""
    ALTER TABLE crop_rules 
    ADD COLUMN IF NOT EXISTS drought_tolerance DOUBLE DEFAULT 0.5
""")

# Set realistic drought tolerance per crop (0 = needs lots of water, 1 = very drought tolerant)
updates = [
    (0.9, "Pearl Millet"),   # Extremely drought tolerant
    (0.8, "Safflower"),      # Deep taproot, very hardy
    (0.5, "LabLab"),         # Moderate
    (0.3, "Faba Feed"),      # Needs good moisture
]

for tolerance, crop in updates:
    con.execute(
        "UPDATE crop_rules SET drought_tolerance = ? WHERE crop_name = ?",
        [tolerance, crop]
    )

print("✅ Updated crop rules:")
print(con.sql("SELECT crop_name, drought_tolerance FROM crop_rules"))
con.close()
