import argparse
import requests
import pandas as pd
import duckdb

LOCATIONS = {
    "serowe": (-22.38, 27.58),
    "gaborone": (-24.65, 25.91),
    "francistown": (-21.17, 27.51),
    "maun": (-19.99, 23.42),
}

def parse_args():
    parser = argparse.ArgumentParser(description="Fetch historical weather data")
    parser.add_argument("--location", type=str, default="serowe", choices=list(LOCATIONS.keys()))
    parser.add_argument("--year", type=int, default=2025, help="Year to fetch (archive API requires past years)")
    return parser.parse_args()

def main():
    args = parse_args()
    lat, lon = LOCATIONS[args.location]
    
    # Dynamically build the URL using the CLI arguments
    url = f"https://archive-api.open-meteo.com/v1/archive?latitude={lat}&longitude={lon}&start_date={args.year}-01-01&end_date={args.year}-12-31&daily=temperature_2m_max,temperature_2m_min,precipitation_sum&timezone=auto"
    
    print(f"🌍 Fetching {args.year} weather data for {args.location.title()}...")
    response = requests.get(url)

    if response.status_code == 200:
        data = response.json()
        
        if "daily" not in data:
            print("❌ No data returned. The year might be in the future or invalid.")
            return

        df = pd.DataFrame(data["daily"])
        
        db_path = "data/crop_data.duckdb"
        con = duckdb.connect(db_path)
        
        con.execute("DROP TABLE IF EXISTS weather")
        con.execute("CREATE TABLE weather AS SELECT * FROM df")
        
        print(f"✅ {args.year} data for {args.location.title()} saved to database!\n")
        print(con.sql("SELECT * FROM weather LIMIT 5"))
        con.close()
    else:
        print(f"❌ Failed. Status code: {response.status_code}")

if __name__ == "__main__":
    main()

