import argparse
import duckdb
import pandas as pd

# Location registry: maps names to (latitude, longitude)
LOCATIONS = {
    "serowe": (-22.38, 27.58),
    "gaborone": (-24.65, 25.91),
    "francistown": (-21.17, 27.51),
    "maun": (-19.99, 23.42),
}


def parse_args():
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Crop suitability scoring for Botswana agriculture"
    )
    parser.add_argument(
        "--location",
        type=str,
        default="serowe",
        choices=list(LOCATIONS.keys()),
        help="Location to analyze (default: serowe)"
    )
    parser.add_argument(
        "--year",
        type=int,
        default=2025,
        help="Year of weather data to analyze (default: 2025)"
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=7.0,
        help="Minimum score for planting windows (default: 7.0)"
    )
    return parser.parse_args()


def climate_score(temp, min_t, opt_min, opt_max, max_t):
    """Score a temperature using the sliding scale."""
    if opt_min <= temp <= opt_max:
        return 10.0
    if min_t <= temp < opt_min:
        span = max(opt_min - min_t, 0.1)
        return 5.0 + 5.0 * ((temp - min_t) / span)
    if opt_max < temp <= max_t:
        span = max(max_t - opt_max, 0.1)
        return 5.0 + 5.0 * ((max_t - temp) / span)
    return 0.0


def find_planting_windows(results_df, threshold=7.0):
    """Find consecutive months where a crop scores above the threshold."""
    windows = []

    for crop in results_df['crop'].unique():
        crop_data = results_df[results_df['crop'] == crop].copy()
        good_months = crop_data[crop_data['score'] >= threshold].sort_values('month_number')

        if good_months.empty:
            continue

        month_numbers = good_months['month_number'].tolist()
        month_names = good_months['month'].tolist()
        scores = good_months['score'].tolist()

        start_idx = 0
        for i in range(1, len(month_numbers) + 1):
            if i == len(month_numbers) or month_numbers[i] != month_numbers[i - 1] + 1:
                window_months = month_names[start_idx:i]
                window_scores = scores[start_idx:i]
                avg_score = sum(window_scores) / len(window_scores)

                windows.append({
                    'crop': crop,
                    'start_month': window_months[0],
                    'end_month': window_months[-1],
                    'avg_score': round(avg_score, 2),
                    'duration_months': len(window_months)
                })
                start_idx = i

    return pd.DataFrame(windows)


def main():
    args = parse_args()

    # Display analysis header
    lat, lon = LOCATIONS[args.location]
    print(f"=== Crop Suitability Report: {args.location.title()}, Botswana ({args.year}) ===")
    print(f"Coordinates: {lat}, {lon} | Planting Threshold: {args.threshold}\n")

    db_path = "data/crop_data.duckdb"
    con = duckdb.connect(db_path)

    weather_df = con.sql("SELECT * FROM weather").fetchdf()
    crop_rules_df = con.sql("SELECT * FROM crop_rules").fetchdf()

    if weather_df.empty:
        print("No weather data found.")
        con.close()
        return

    # 1. Prepare daily data
    weather_df['avg_temp'] = (
        weather_df['temperature_2m_max'] + weather_df['temperature_2m_min']
    ) / 2
    weather_df['time'] = pd.to_datetime(weather_df['time'])
    weather_df = weather_df.set_index('time')

    # 2. Resample to Monthly Averages
    monthly_df = weather_df.resample('MS').mean().dropna()

    print("--- Calculating Monthly Recommendations ---")
    all_results = []

    # 3. Loop through every month and every crop
    for month_date, row in monthly_df.iterrows():
        month_name = month_date.strftime('%B')
        month_number = month_date.month
        month_temp = row['avg_temp']
        month_rain = row['precipitation_sum']

        for index, rule in crop_rules_df.iterrows():
            crop_name = rule['crop_name']
            min_t = rule['min_temp']
            opt_min = rule['optimal_min']
            opt_max = rule['optimal_max']
            max_t = rule['max_temp']
            drought_tol = rule['drought_tolerance']

            score = climate_score(month_temp, min_t, opt_min, opt_max, max_t)

            # Drought Month Penalty (scaled by tolerance)
            if month_rain < 1.0 and score > 0:
                penalty = 1.0 - drought_tol
                score = score * (1 - penalty * 0.7)

            all_results.append({
                "month_number": month_number,
                "month": month_name,
                "crop": crop_name,
                "score": round(score, 2),
                "avg_temp": round(month_temp, 1),
                "avg_rain": round(month_rain, 1)
            })

    # 4. Save results to database
    results_df = pd.DataFrame(all_results)
    con.execute("DROP TABLE IF EXISTS monthly_recommendations")
    con.execute("CREATE TABLE monthly_recommendations AS SELECT * FROM results_df")
    print("✅ Results saved to database table: 'monthly_recommendations'\n")

    # 5. Print best crop per month
    print("--- Best Crop For Each Month ---")
    results_df = results_df.sort_values(by='score', ascending=False)
    best_per_month = results_df.loc[results_df.groupby('month_number')['score'].idxmax()]
    best_per_month = best_per_month.sort_values('month_number')

    for index, row in best_per_month.iterrows():
        print(f"{row['month']}: {row['crop']} (Score: {row['score']})")

    # 6. Find and display planting windows
    print(f"\n--- Planting Windows (Score >= {args.threshold}) ---")
    windows_df = find_planting_windows(results_df, threshold=args.threshold)

    if windows_df.empty:
        print("No suitable planting windows found.")
    else:
        windows_df = windows_df.sort_values('avg_score', ascending=False)

        for index, row in windows_df.iterrows():
            if row['start_month'] == row['end_month']:
                duration = f"{row['start_month']}"
            else:
                duration = f"{row['start_month']} – {row['end_month']}"

            print(
                f"{row['crop']}: Plant {duration} "
                f"({row['duration_months']} month(s), Avg Score: {row['avg_score']})"
            )

    con.close()


if __name__ == "__main__":
    main()
