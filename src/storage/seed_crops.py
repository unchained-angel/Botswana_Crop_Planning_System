import duckdb
import pandas as pd
import os


def seed_database():
    """Load CSV data files into DuckDB."""
    db_path = "data/crop_data.duckdb"
    con = duckdb.connect(db_path)

    # 1. Load regions
    regions_path = "data/regions.csv"
    if os.path.exists(regions_path):
        regions_df = pd.read_csv(regions_path)
        con.execute("DROP TABLE IF EXISTS regions")
        con.execute("CREATE TABLE regions AS SELECT * FROM regions_df")
        print(f"✅ Loaded {len(regions_df)} regions into database")
    else:
        print(f"❌ {regions_path} not found")

    # 2. Load crop rules
    crops_path = "data/crop_rules.csv"
    if os.path.exists(crops_path):
        crops_df = pd.read_csv(crops_path)
        con.execute("DROP TABLE IF EXISTS crop_rules")
        con.execute("CREATE TABLE crop_rules AS SELECT * FROM crops_df")
        print(f"✅ Loaded {len(crops_df)} crops into database")
    else:
        print(f"❌ {crops_path} not found")

    # 3. Verify
    print("\n--- Regions ---")
    print(con.sql("SELECT region_id, region_name, koppen_code FROM regions"))
    print("\n--- Crops ---")
    print(con.sql("SELECT crop_name, crop_category, suitable_regions FROM crop_rules"))

    con.close()
    print("\n🎉 Database seeded successfully!")


if __name__ == "__main__":
    seed_database()

