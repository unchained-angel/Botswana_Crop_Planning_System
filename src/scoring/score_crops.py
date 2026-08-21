import argparse
import os
import duckdb
import pandas as pd

# Botswana agricultural cycles
CYCLES = {
    "Cycle 1: Summer (Nov-Feb)": [11, 12, 1, 2],
    "Cycle 2: Autumn (Mar-May)": [3, 4, 5],
    "Cycle 3: Winter (Jun-Aug)": [6, 7, 8],
    "Cycle 4: Spring (Sep-Oct)": [9, 10],
}

# Rotation rules based on crop category
ROTATION_RULES = {
    "Cereal": "Follow with Pulse to restore soil nitrogen",
    "Dual-Purpose Cereal": "Follow with Pulse to restore soil nitrogen",
    "Pulse": "Follow with Cereal to utilise fixed nitrogen",
    "Oilseed": "Follow with Pulse for nitrogen fixation",
    "Tuber": "Follow with Cereal to utilise residual nutrients",
}


def parse_args():
    parser = argparse.ArgumentParser(
        description="Crop suitability scoring for Botswana agriculture"
    )
    parser.add_argument(
        "--region", type=str, default="A",
        choices=["A", "B", "C"],
        help="Region: A (Semi-Arid), B (Desert), C (Savanna)"
    )
    parser.add_argument(
        "--year", type=int, default=2025,
        help="Year of weather data (default: 2025)"
    )
    parser.add_argument(
        "--threshold", type=float, default=7.0,
        help="Minimum score for viable crops (default: 7.0)"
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


def get_cycle_scores(monthly_results_df):
    """Group monthly scores into cycles and rank crops per cycle."""
    cycle_results = []

    for cycle_name, months in CYCLES.items():
        # Filter months belonging to this cycle
        cycle_data = monthly_results_df[
            monthly_results_df['month_number'].isin(months)
        ]

        if cycle_data.empty:
            continue

        # Average score per crop across the cycle's months
        crop_averages = cycle_data.groupby(
            ['crop', 'crop_category']
        )['score'].mean().reset_index()

        crop_averages = crop_averages.sort_values('score', ascending=False)

        # Take top 3 crops
        top_crops = crop_averages.head(3)

        for rank, (_, row) in enumerate(top_crops.iterrows(), 1):
            cycle_results.append({
                'cycle': cycle_name,
                'rank': rank,
                'crop': row['crop'],
                'crop_category': row['crop_category'],
                'avg_score': round(row['score'], 2)
            })

    return pd.DataFrame(cycle_results)


def get_rotation_note(category):
    return ROTATION_RULES.get(category, "Consider fallow period")


def get_paddock_plan(cycle_results_df):
    """Generate a 3-year paddock rotation from top crops."""
    # Get unique top crops across all cycles, ordered by average score
    top_crops = cycle_results_df[
        cycle_results_df['rank'] == 1
    ].drop_duplicates(subset='crop').head(3)

    if len(top_crops) < 3:
        # Fill with rank 2 crops if we don't have 3 unique top crops
        extra = cycle_results_df[
            cycle_results_df['rank'] == 2
        ].drop_duplicates(subset='crop')
        for _, row in extra.iterrows():
            if len(top_crops) >= 3:
                break
            if row['crop'] not in top_crops['crop'].values:
                top_crops = pd.concat([top_crops, pd.DataFrame([row])])

    crop_list = top_crops['crop'].tolist()[:3]

    if len(crop_list) < 3:
        return None

    paddocks = []
    for i in range(3):
        # Rotate: each paddock starts at a different crop
        rotated = crop_list[i:] + crop_list[:i]
        paddocks.append({
            'paddock': f'Paddock {i + 1}',
            'year_1': rotated[0],
            'year_2': rotated[1],
            'year_3': rotated[2]
        })

    return pd.DataFrame(paddocks)


def print_report_header(region_info, year, threshold, crop_count):
    width = 62
    print("\n" + "═" * width)
    print(f"  CROP SUITABILITY REPORT — REGION {region_info['region_id']}")
    print(f"  {region_info['region_name']} ({region_info['koppen_code']})")
    print("═" * width)
    print(f"  Districts: {region_info['districts']}")
    print(f"  Year: {year} | Threshold: {threshold} | Crops: {crop_count}")
    print("═" * width)


def print_cycle_report(cycle_results_df, threshold):
    for cycle_name in CYCLES.keys():
        cycle_data = cycle_results_df[
            cycle_results_df['cycle'] == cycle_name
        ]

        print(f"\n  🌱 {cycle_name.upper()}")
        print(f"  {'─' * 56}")

        if cycle_data.empty:
            print(f"  No crops above threshold ({threshold}) in this cycle.")
            print(f"  Recommendation: Fallow or cover crop")
            continue

        for _, row in cycle_data.iterrows():
            rank_label = "Best" if row['rank'] == 1 else f"Alt {row['rank'] - 1}"
            print(
                f"  {rank_label:<6} {row['crop']:<25} "
                f"({row['crop_category']:<20}) "
                f"Score: {row['avg_score']:.1f}"
            )

        # Rotation note based on the top crop
        top_crop = cycle_data.iloc[0]
        rotation_note = get_rotation_note(top_crop['crop_category'])
        print(f"  🔄 Rotation: {rotation_note}")


def print_paddock_plan(paddock_df):
    if paddock_df is None:
        print("\n  Not enough crop diversity for a paddock rotation plan.")
        return

    print(f"\n  🔄 SUGGESTED 3-YEAR PADDOCK ROTATION")
    print(f"  {'─' * 56}")
    print(f"  {'Paddock':<12} {'Year 1':<20} {'Year 2':<20} {'Year 3':<20}")
    print(f"  {'─'*12} {'─'*20} {'─'*20} {'─'*20}")

    for _, row in paddock_df.iterrows():
        print(
            f"  {row['paddock']:<12} "
            f"{row['year_1']:<20} "
            f"{row['year_2']:<20} "
            f"{row['year_3']:<20}"
        )
    print()


def export_csv(cycle_results_df, monthly_results_df, paddock_df, region_id, year):
    output_dir = "data/outputs"
    os.makedirs(output_dir, exist_ok=True)

    # Export cycle recommendations
    cycle_path = f"{output_dir}/cycle_recommendations_region{region_id}_{year}.csv"
    cycle_results_df.to_csv(cycle_path, index=False)

    # Export monthly scores
    monthly_path = f"{output_dir}/monthly_scores_region{region_id}_{year}.csv"
    monthly_results_df.to_csv(monthly_path, index=False)

    # Export paddock plan
    paddock_path = f"{output_dir}/paddock_rotation_region{region_id}_{year}.csv"
    if paddock_df is not None:
        paddock_df.to_csv(paddock_path, index=False)

    print(f"  💾 Reports exported to:")
    print(f"     → {cycle_path}")
    print(f"     → {monthly_path}")
    print(f"     → {paddock_path}\n")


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
        print("  ❌ No weather data. Run: python -m src.ingest.weather")
        con.close()
        return

    # 3. Load crops filtered by region
    all_crops_df = con.sql("SELECT * FROM crop_rules").fetchdf()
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

    monthly_results_df = pd.DataFrame(all_results)

    # 7. Save monthly results to database
    con.execute("DROP TABLE IF EXISTS monthly_recommendations")
    con.execute("CREATE TABLE monthly_recommendations AS SELECT * FROM monthly_results_df")

    # 8. Group into cycles and rank
    cycle_results_df = get_cycle_scores(monthly_results_df)

    # Filter by threshold
    cycle_results_df = cycle_results_df[
        cycle_results_df['avg_score'] >= args.threshold
    ]

    # 9. Generate paddock rotation plan
    paddock_df = get_paddock_plan(cycle_results_df)

    # 10. Display reports
    print_cycle_report(cycle_results_df, args.threshold)
    print_paddock_plan(paddock_df)

    # 11. Export CSV files
    export_csv(cycle_results_df, monthly_results_df, paddock_df, args.region, args.year)

    con.close()


if __name__ == "__main__":
    main()
