import argparse
import os
import duckdb
import pandas as pd


def parse_args():
    parser = argparse.ArgumentParser(
        description="Crop suitability scoring for Botswana agriculture"
    )
    parser.add_argument(
        "--region", type=str, default="A",
        choices=["A", "B", "C"],
        help="Region to analyze: A (Semi-Arid), B (Desert), C (Savanna)"
    )
    parser.add_argument(
        "--year", type=int, default=2025,
        help="Year of weather data (default: 2025)"
    )
    parser.add_argument(
        "--threshold", type=float, default=7.0,
        help="Minimum score for planting windows (default: 7.0)"
    )
    return parser.parse_args()


def climate_score(temp, min_t, opt_min, opt_max, max_t):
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


def print_report_header(region_info, year, threshold, crop_count):
    width = 60
    print("\n" + "═" * width)
    print(f"  CROP SUITABILITY REPORT")
    print(f"  Region {region_info['region_id']}: {region_info['region_name']}")
    print("═" * width)
    print(f"  Köppen Zone: {region_info['koppen_code']}")
    print(f"  Districts: {region_info['districts']}")
    print(f"  Year: {year} | Threshold: {threshold}")
    print(f"  Crops Evaluated: {crop_count}")
    print("═" * width + "\n")


def print_planting_windows(windows_df):
    if windows_df.empty:
        print("  No suitable planting windows found.\n")
        return

    print("  📅 PLANTING WINDOWS")
    print(f"  {'Crop':<25} {'Window':<25} {'Months':<8} {'Score':<6}")
    print(f"  {'─'*25} {'─'*25} {'─'*8} {'─'*6}")

    for _, row in windows_df.iterrows():
        if row['start_month'] == row['end_month']:
            window = row['start_month']
        else:
            window = f"{row['start_month']} – {row['end_month']}"
        print(f"  {row['crop']:<25} {window:<25} {row['duration_months']:<8} {row['avg_score']:<6.2f}")
    print()


def export_csv(windows_df, results_df, region_id, year):
    output_dir = "data/outputs"
    os.makedirs(output_dir, exist_ok=True)

    windows_path = f"{output_dir}/planting_windows_region{region_id}_{year}.csv"
    windows_df.to_csv(windows_path, index=False)

    monthly_path = f"{output_dir}/monthly_scores_region{region_id}_{year}.csv"
    results_df.to_csv(monthly_path, index=False)

    print(f"  💾 Reports exported to:")
    print(f"     → {windows_path}")
    print(f"     → {monthly_path}\n")


def main():
    args = parse_args()

    db_path = "data/crop_data.duckdb"
    con = duckdb.connect(db_path)

    # 1. Get region info
    region_df = con.sql(
        f"SELECT * FROM regions WHERE region_id = '{args.region}'"
    ).fetchdf()

    if region_df.empty:
        print(f"  ❌ Region {args.region} not found. Run seed script first.")
        con.close()
        return

    region_info = region_df.iloc[0].to_dict()

    # 2. Load weather data
    weather_df = con.sql("SELECT * FROM weather").fetchdf()
    if weather_df.empty:
        print("  ❌ No weather data found. Run the weather fetcher first.")
        con.close()
        return

    # 3. Load crops filtered by region
    all_crops_df = con.sql("SELECT * FROM crop_rules").fetchdf()

    # Filter: only crops suitable for this region
    region_crops_df = all_crops_df[
        all_crops_df['suitable_regions'].apply(
            lambda x: args.region in x.split('|')
        )
    ]

    if region_crops_df.empty:
        print(f"  ❌ No crops found for Region {args.region}.")
        con.close()
        return

    # 4. Display header
    print_report_header(region_info, args.year, args.threshold, len(region_crops_df))

    # 5. Prepare weather data
    weather_df['avg_temp'] = (
        weather_df['temperature_2m_max'] + weather_df['temperature_2m_min']
    ) / 2
    weather_df['time'] = pd.to_datetime(weather_df['time'])
    weather_df = weather_df.set_index('time')
    monthly_df = weather_df.resample('MS').mean().dropna()

    # 6. Score every crop for every month
    all_results = []
    for month_date, row in monthly_df.iterrows():
        month_name = month_date.strftime('%B')
        month_number = month_date.month
        month_temp = row['avg_temp']
        month_rain = row['precipitation_sum']

        for _, rule in region_crops_df.iterrows():
            crop_name = rule['crop_name']
            min_t = rule['min_temp']
            opt_min = rule['optimal_min']
            opt_max = rule['optimal_max']
            max_t = rule['max_temp']
            drought_tol = rule['drought_tolerance']

            score = climate_score(month_temp, min_t, opt_min, opt_max, max_t)

            if month_rain < 1.0 and score > 0:
                penalty = 1.0 - drought_tol
                score = score * (1 - penalty * 0.7)

            all_results.append({
                "month_number": month_number,
                "month": month_name,
                "crop": crop_name,
                "crop_category": rule['crop_category'],
                "score": round(score, 2),
                "avg_temp": round(month_temp, 1),
                "avg_rain": round(month_rain, 1)
            })

    # 7. Save to database
    results_df = pd.DataFrame(all_results)
    con.execute("DROP TABLE IF EXISTS monthly_recommendations")
    con.execute("CREATE TABLE monthly_recommendations AS SELECT * FROM results_df")

    # 8. Find planting windows
    windows_df = find_planting_windows(results_df, threshold=args.threshold)
    if not windows_df.empty:
        windows_df = windows_df.sort_values('avg_score', ascending=False)

    # 9. Display report
    print_planting_windows(windows_df)

    # 10. Top recommendation
    if not windows_df.empty:
        top = windows_df.iloc[0]
        if top['start_month'] == top['end_month']:
            window_str = top['start_month']
        else:
            window_str = f"{top['start_month']} – {top['end_month']}"
        print(f"  🏆 TOP RECOMMENDATION FOR REGION {args.region}")
        print(f"     {top['crop']}: Plant {window_str} (Score: {top['avg_score']})\n")

    # 11. Export CSV
    export_csv(windows_df, results_df, args.region, args.year)

    con.close()


if __name__ == "__main__":
    main()
