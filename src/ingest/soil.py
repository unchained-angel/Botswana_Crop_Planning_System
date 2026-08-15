import requests
import pandas as pd
import duckdb

def main():
    url = "https://api.open-meteo.com/v1/forecast?latitude=-22.38&longitude=27.58&past_days=7&daily=temperature_2m_max,temperature_2m_min&timezone=Africa/Gaborone"
    
    print("Fetching real temperature data for Serowe, Botswana...")
    response = requests.get(url)

    if response.status_code == 200:
        data = response.json()
        daily_data = data["daily"]
        df = pd.DataFrame(daily_data)
        
        # 1. Connect to the DuckDB database file
        db_path = "data/crop_data.duckdb"
        con = duckdb.connect(db_path)
        
        # 2. Save the DataFrame into a table called 'weather'
        # (We drop the old table first so we don't get errors running it twice)
        con.execute("DROP TABLE IF EXISTS weather")
        con.execute("CREATE TABLE weather AS SELECT * FROM df")
        
        print("\nData saved to local database!")
        
        # 3. Read it back using SQL to prove it worked
        print("\nReading back from the database using SQL:")
        print(con.sql("SELECT * FROM weather"))
        
        con.close()
    else:
        print(f"Failed. Status code: {response.status_code}")

if __name__ == "__main__":
    main()
