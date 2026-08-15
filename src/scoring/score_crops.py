import duckdb
import pandas as pd

def score_sorghum(avg_temp):
    """Our custom scoring rule for Sorghum."""
    if 20 <= avg_temp <= 30:
        return 10  # Optimal
    elif 10 <= avg_temp < 20:
        return 5   # Sub-optimal but growing
    else:
        return 0   # Too cold

def main():
    # 1. Connect to database
    db_path = "data/crop_data.duckdb"
    con = duckdb.connect(db_path, read_only=True)

    # 2. Load data and calculate average temp
    df = con.sql("SELECT * FROM weather").fetchdf()
    df['avg_temp'] = (df['temperature_2m_max'] + df['temperature_2m_min']) / 2

    # 3. Apply our custom scoring function to the 'avg_temp' column
    df['sorghum_score'] = df['avg_temp'].apply(score_sorghum)

    # 4. Calculate the final overall score (average of all daily scores)
    final_score = df['sorghum_score'].mean()

    print("\n--- Serowe Sorghum Scoring ---")
    print(df)
    print(f"\nOverall Sorghum Suitability Score for mid-August: {final_score:.2f} out of 10")

    con.close()

if __name__ == "__main__":
    main()
