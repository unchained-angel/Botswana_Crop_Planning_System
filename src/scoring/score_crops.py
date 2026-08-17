import duckdb
import pandas as pd


def daily_score(temp, min_t, opt_min, opt_max, max_t):
    """
    Score one day of temperature for one crop.

    10 = perfect temperature
    5 to 10 = acceptable but not perfect
    0 = outside survivable range
    """

    if opt_min <= temp <= opt_max:
        return 10.0

    if min_t <= temp < opt_min:
        span = max(opt_min - min_t, 0.1)
        return 5.0 + 5.0 * ((temp - min_t) / span)

    if opt_max < temp <= max_t:
        span = max(max_t - opt_max, 0.1)
        return 5.0 + 5.0 * ((max_t - temp) / span)

    return 0.0


def main():
    # 1. Connect to the database
    db_path = "data/crop_data.duckdb"
    con = duckdb.connect(db_path, read_only=True)

    # 2. Load the weather data and calculate average temperature
    weather_df = con.sql("SELECT * FROM weather").fetchdf()

    if weather_df.empty:
        print("No weather data found in the database.")
        con.close()
        return

    weather_df['avg_temp'] = (
        weather_df['temperature_2m_max'] + weather_df['temperature_2m_min']
    ) / 2

    # 3. Load the crop rules
    crop_rules_df = con.sql("SELECT * FROM crop_rules").fetchdf()

    print("--- Daily Average Temps ---")
    print(weather_df[['time', 'avg_temp']])
    print("\n--- Evaluating Crops against the Rules ---")

    results = []
    avg_temps = weather_df['avg_temp'].tolist()

    # 4. Loop through every crop in our database
    for index, rule in crop_rules_df.iterrows():
        crop_name = rule['crop_name']
        min_t = rule['min_temp']
        opt_min = rule['optimal_min']
        opt_max = rule['optimal_max']
        max_t = rule['max_temp']

        daily_scores = []

        # Check every day's temperature against this crop's rules
        for temp in avg_temps:
            daily_scores.append(
                daily_score(temp, min_t, opt_min, opt_max, max_t)
            )

        # Calculate the overall score for the stored period
        final_score = sum(daily_scores) / len(daily_scores)
        results.append({"crop": crop_name, "score": final_score})
        print(f"{crop_name}: {final_score:.2f} out of 10")

    # 5. Find the winner
    results_df = pd.DataFrame(results)
    winner = results_df.loc[results_df['score'].idxmax()]

    print(
        f"\n🏆 The best crop for the selected period is: "
        f"{winner['crop']} with a score of {winner['score']:.2f}!"
    )

    con.close()


if __name__ == "__main__":
    main()  
