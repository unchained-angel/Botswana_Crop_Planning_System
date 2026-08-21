import argparse
import requests
import pandas as pd
import duckdb


def parse_args():
    parser = argparse.ArgumentParser(description="Fetch historical weather data by region")
    parser.add_argument(
        "--region", type=str, default="A",
        choices=["A", "B", "C"],
        help="Region: A (Semi-Arid), B (Desert), C (Savanna)"
    )
    parser.add_argument(
        "--year", type=int, default=2025,
        help="Year to fetch (default: 2025)"
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # Read region coordinates from database
    db_path = "data/crop_data.duckdb"
    con = duckdb.connect(db_path, read_only=True)

    region_df = con.sql(
        f"SELECT * FROM regions WHERE region_id = '{args.region}'"
    ).fetchdf()
    con.close()

    if region_df.empty:
        print(f"❌ Region {args.region} not found. Run: python -m src.storage.seed_crops")
        return

    region_info = region_df.iloc[0]
    lat = region_info['latitude']
    lon = region_info['longitude']
    zone_name = region_info['region_name']

    # Build API URL dynamically
    url = (
        f"https://archive-api.open-meteo.com/v1/archive"
        f"?latitude={lat}&longitude={lon}"
        f"&start_date={args.year}-01-01&end_date={args.year}-12-31"
        f"&daily=temperature_2m_max,temperature_2m_min,precipitation_sum"
        f"&timezone=auto"
    )

    print(f"🌍 Fetching {args.year} weather for Region {args.region}: {zone_name}")
    print(f"   Coordinates: {lat}, {lon}")

    response = requests.get(url)

    if response.status_code == 200:
        data = response.json()

        if "daily" not in data:
            print("❌ No data returned. Year may be in the future.")
            return

        df = pd.DataFrame(data["daily"])

        con = duckdb.connect(db_path)
        con.execute("DROP TABLE IF EXISTS weather")
        con.execute("CREATE TABLE weather AS SELECT * FROM df")

        print(f"✅ {args.year} data saved to database!\n")
        print(con.sql("SELECT * FROM weather LIMIT 5"))
        con.close()
    else:
        print(f"❌ Failed. Status code: {response.status_code}")


if __name__ == "__main__":
    main()
