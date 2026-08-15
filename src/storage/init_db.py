import pandas as pd
import duckdb

def main():
    # 1. Define the temperature rules for the new crop list
    crop_data = {
        "crop_name": ["Pearl Millet", "LabLab", "Faba Feed", "Safflower"],
        "min_temp": [12, 10, 0, -2],       # Stops growing below this
        "optimal_min": [25, 18, 15, 15],   # Perfect growing starts here
        "optimal_max": [35, 30, 20, 25],   # Perfect growing ends here
        "max_temp": [45, 35, 25, 30]       # Too hot above this
    }
    
    # Turn it into a Pandas DataFrame
    df = pd.DataFrame(crop_data)
    
    print("--- Crop Rules to be Saved ---")
    print(df)
    
    # 2. Connect to the database (read/write mode)
    db_path = "data/crop_data.duckdb"
    con = duckdb.connect(db_path)
    
    # 3. Save to a new table called 'crop_rules'
    con.execute("DROP TABLE IF EXISTS crop_rules")
    con.execute("CREATE TABLE crop_rules AS SELECT * FROM df")
    
    print("\nCrop rules successfully saved to database!")
    
    # 4. Verify by reading it back
    print("\n--- Reading back from DB ---")
    print(con.sql("SELECT * FROM crop_rules"))
    
    con.close()

if __name__ == "__main__":
    main()
