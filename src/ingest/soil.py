import argparse
import requests
import duckdb
import pandas as pd
import time

# ISRIC SoilGrids API base URL
SOILGRIDS_API = "https://rest.isric.org/soilgrids/v2.0/properties/query"
# Soil properties to fetch (SOC = Soil Organic Carbon)
SOIL_PROPERTIES = ["phh2o", "clay", "sand", "soc"]

def parse_args():
    parser = argparse.ArgumentParser(description="Fetch soil data for a region")
    parser.add_argument(
        "--region", type=str, default="A",
        choices=["A", "B", "C"],
        help="Region: A (Semi-Arid), B (Desert), C (Savanna)"
    )
    return parser.parse_args()

def fetch_soil_data(lat, lon, max_retries=3):
    """Fetch soil properties from ISRIC SoilGrids API with retry logic."""
    params = {
        "lon": lon,
        "lat": lat,
        "property": SOIL_PROPERTIES,
    }
    
    for attempt in range(max_retries):
        try:
            print(f"   Fetching soil data from ISRIC SoilGrids (attempt {attempt + 1}/{max_retries})...")
            
            # Increased timeout to 90 seconds
            response = requests.get(SOILGRIDS_API, params=params, timeout=90)
            response.raise_for_status()
            data = response.json()
            
            soil_info = {}
            layers = data.get("properties", {}).get("layers", [])
            
            for layer in layers:
                prop_name = layer.get("name")
                if not prop_name:
                    continue
                
                depths = layer.get("depths", [])
                if not depths:
                    continue
                
                # Try to find 0-5cm first
                target_depth = None
                for depth_entry in depths:
                    label = depth_entry.get("label", "")
                    if "0-5" in label:
                        target_depth = depth_entry
                        break
                
                # Fallback: use shallowest available depth
                if target_depth is None:
                    target_depth = depths[0]
                    print(f"   ⚠️  Topsoil (0-5cm) masked for {prop_name}. Using {target_depth.get('label', 'unknown')}.")
                
                values = target_depth.get("values", {})
                mean_value = values.get("mean")
                
                if mean_value is not None:
                    soil_info[prop_name] = mean_value
            
            # Unit conversions
            if "phh2o" in soil_info:
                soil_info["phh2o"] = soil_info["phh2o"] / 10.0
            if "clay" in soil_info:
                soil_info["clay"] = soil_info["clay"] / 10.0
            if "sand" in soil_info:
                soil_info["sand"] = soil_info["sand"] / 10.0
            if "soc" in soil_info:
                soil_info["soc"] = soil_info["soc"] / 10.0
            
            if not soil_info:
                print("   ⚠️  API returned no usable soil values.")
                return None
            
            return soil_info
            
        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt  # 1, 2, 4 seconds
                print(f"   ⏱️  Timeout. Retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                print(f"   ❌ Failed after {max_retries} attempts. ISRIC servers are unresponsive.")
                return None
                
        except requests.exceptions.RequestException as e:
            print(f"   ❌ API Error: {e}")
            return None
    
    return None

def classify_texture(clay, sand):
    """Classify soil texture based on clay and sand percentages."""
    if clay is None or sand is None:
        return "Unknown"
    
    if clay >= 40:
        return "Clay"
    elif sand >= 85:
        return "Sand"
    elif sand >= 70:
        return "Loamy Sand"
    elif clay >= 27 and sand <= 45:
        return "Clay Loam"
    elif clay >= 20 and sand <= 52:
        return "Silt Loam"
    elif sand >= 52:
        return "Sandy Loam"
    else:
        return "Loam"

def main():
    args = parse_args()
    
    db_path = "data/crop_data.duckdb"
    con = duckdb.connect(db_path)
    
    region_df = con.sql(
        f"SELECT * FROM regions WHERE region_id = '{args.region}'"
    ).fetchdf()
    
    if region_df.empty:
        print(f"❌ Region {args.region} not found. Run seed script first.")
        con.close()
        return
    
    region_info = region_df.iloc[0]
    lat = region_info['latitude']
    lon = region_info['longitude']
    zone_name = region_info['region_name']
    
    print(f"🪨 Fetching Soil Data for Region {args.region}: {zone_name}")
    print(f"   Coordinates: {lat}, {lon}")
    
    soil_info = fetch_soil_data(lat, lon)
    
    if soil_info is None:
        con.close()
        return
    
    ph = soil_info.get("phh2o")
    clay = soil_info.get("clay")
    sand = soil_info.get("sand")
    soc = soil_info.get("soc")
    
    print(f"\nSoil Properties (Topsoil):")
    print(f"   {'─' * 40}")
    
    if ph is not None:
        print(f"   pH Level:         {ph:.1f}")
    if clay is not None:
        print(f"   Clay Content:     {clay:.1f}%")
    if sand is not None:
        print(f"   Sand Content:     {sand:.1f}%")
    if soc is not None:
        print(f"   Organic Carbon:   {soc:.2f}%")
    
    texture = classify_texture(clay, sand)
    print(f"   Soil Texture:     {texture}")
    
    # Save to database
    soil_df = pd.DataFrame([{
        "region_id": args.region,
        "ph": ph,
        "clay_pct": clay,
        "sand_pct": sand,
        "organic_carbon_pct": soc,
        "texture": texture
    }])
    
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
    
    con.execute(f"DELETE FROM soil_data WHERE region_id = '{args.region}'")
    con.execute("INSERT INTO soil_data SELECT * FROM soil_df")
    
    print(f"\n✅ Soil data for Region {args.region} saved to database!")
    print(con.sql("SELECT * FROM soil_data"))
    
    con.close()

if __name__ == "__main__":
    main()
