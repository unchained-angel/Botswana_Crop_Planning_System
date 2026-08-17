import requests
import pandas as pd
import duckdb

def main():
    # Switched to archive-api for a full year (2025) and added precipitation_sum!
    url = "https://archive-api.open-meteo.com/v1/archive?latitude=-22.38&longitude=27.58&start_date=2025-01-01&end_date=2025-12-31&daily=temperature_2m_max,temperature_2m_min,precipitation_sum&timezone=Africa/Gaborone"
    
    print("Fetching a full year of historical weather and rainfall for Serowe...")
    response = requests.get(url)

    if response.status_code == 200:
        data = response.json()
        daily_data = data["daily"]
        df = pd.DataFrame(daily_data)
        
        # 1. Connect to the DuckDB database file
        db_path = "data/crop_data.duckdb"
        con = duckdb.connect(db_path)
        
        # 2. Save the DataFrame into a table called 'weather'
        con.execute("DROP TABLE IF EXISTS weather")
        con.execute("CREATE TABLE weather AS SELECT * FROM df")
        
        print("\nFull year of data saved to local database!")
        
        # 3. Read a small sample back to prove it worked
        print("\nSample of the new data (first 5 days):")
        print(con.sql("SELECT * FROM weather LIMIT 5"))
        
        con.close()
    else:
        print(f"Failed. Status code: {response.status_code}")

if __name__ == "__main__":
    main()

