import duckdb
import pandas as pd

def main():
    # 1. Connect to the database
    db_path = "data/crop_data.duckdb"
    con = duckdb.connect(db_path, read_only=True)

    # 2. Load the weather data and calculate average temperature
    weather_df = con.sql("SELECT * FROM weather").fetchdf()
    weather_df['avg_temp'] = (weather_df['temperature_2m_max'] + weather_df['temperature_2m_min']) / 2
    
    # 3. Load the crop rules we just saved!
    crop_rules_df = con.sql("SELECT * FROM crop_rules").fetchdf()

    print("--- Serowe Mid-August Daily Average Temps ---")
    print(weather_df[['time', 'avg_temp']])
    print("\n--- Evaluating Crops against the Rules ---")
    
    results = []
    # Extract the average temps into a simple list to loop through
    avg_temps = weather_df['avg_temp'].tolist()

    # 4. Loop through every crop in our database
    for index, rule in crop_rules_df.iterrows():
        crop_name = rule['crop_name']
        min_t = rule['min_temp']
        opt_min = rule['optimal_min']
        opt_max = rule['optimal_max']
        max_t = rule['max_temp']
        
        daily_scores = []
        
        # Check every single day's temperature against this crop's rules
        for temp in avg_temps:
            if opt_min <= temp <= opt_max:
                daily_scores.append(10) # Perfect!
            elif min_t <= temp <= max_t:
                daily_scores.append(5)  # Surviving
            else:
                daily_scores.append(0)  # Too hot or too cold
                
        # Calculate the overall score for the 2-week period
        final_score = sum(daily_scores) / len(daily_scores)
        results.append({"crop": crop_name, "score": final_score})
        print(f"{crop_name}: {final_score:.2f} out of 10")

    # 5. Find the winner
    results_df = pd.DataFrame(results)
    winner = results_df.loc[results_df['score'].idxmax()]

    print(f"\n🏆 The best crop for Serowe in mid-August is: {winner['crop']} with a score of {winner['score']:.2f}!")

    con.close()

if __name__ == "__main__":
    main()
