import streamlit as st
import duckdb
import pandas as pd
import plotly.express as px
import os

# Page config
st.set_page_config(
    page_title="ITNA — Botswana Crop Planner",
    page_icon="🌾",
    layout="wide"
)

# Agricultural cycles (matches CLI)
CYCLES = {
    "Cycle 1: Summer (Nov-Feb)": [11, 12, 1, 2],
    "Cycle 2: Autumn (Mar-May)": [3, 4, 5],
    "Cycle 3: Winter (Jun-Aug)": [6, 7, 8],
    "Cycle 4: Spring (Sep-Oct)": [9, 10],
}

ROTATION_RULES = {
    "Cereal": "Follow with Pulse to restore soil nitrogen",
    "Dual-Purpose Cereal": "Follow with Pulse to restore soil nitrogen",
    "Pulse": "Follow with Cereal to utilise fixed nitrogen",
    "Oilseed": "Follow with Pulse for nitrogen fixation",
    "Tuber": "Follow with Cereal to utilise residual nutrients",
}

# Title
st.title("🌾 ITNA — Crop Suitability Analysis")
st.markdown("**Botswana Regional Agricultural Planning Tool — v2.1**")

# Sidebar
st.sidebar.header("⚙️ Configuration")
region = st.sidebar.selectbox(
    "Select Region",
    ["A", "B", "C"],
    format_func=lambda x: {
        "A": "Region A — Hot Semi-Arid (Serowe, Gaborone)",
        "B": "Region B — Hot Desert (Tsabong, Kalahari)",
        "C": "Region C — Tropical Savanna (Maun, Okavango)"
    }[x]
)

year = st.sidebar.number_input("Year", min_value=2020, max_value=2030, value=2025)
threshold = st.sidebar.slider("Minimum Score Threshold", 5.0, 9.0, 7.0, 0.5)

# Database connection
db_path = "data/crop_data.duckdb"

try:
    con = duckdb.connect(db_path, read_only=True)

    # Region info
    region_df = con.sql(f"SELECT * FROM regions WHERE region_id = '{region}'").fetchdf()
    if region_df.empty:
        st.error("Region not found. Run seed script first.")
        st.stop()
    region_info = region_df.iloc[0].to_dict()

    # Soil data (optional)
    soil_info = None
    try:
        soil_df = con.sql(f"SELECT * FROM soil_data WHERE region_id = '{region}'").fetchdf()
        if not soil_df.empty:
            soil_info = soil_df.iloc[0].to_dict()
    except Exception:
        pass

    # Weather data
    weather_df = con.sql("SELECT * FROM weather").fetchdf()

    # Monthly recommendations
    monthly_df = con.sql("SELECT * FROM monthly_recommendations").fetchdf()

    con.close()

    # ─── HEADER ───────────────────────────────────────────────
    st.subheader(f"Region {region}: {region_info['region_name']} ({region_info['koppen_code']})")
    st.markdown(f"**Districts:** {region_info['districts']}")

    # Soil metrics row
    if soil_info is not None:
        c1, c2, c3, c4, c5 = st.columns(5)
        c1.metric("pH", f"{soil_info['ph']:.1f}")
        c2.metric("Sand", f"{soil_info['sand_pct']:.0f}%")
        c3.metric("Clay", f"{soil_info['clay_pct']:.0f}%")
        c4.metric("Organic C", f"{soil_info['organic_carbon_pct']:.2f}%")
        c5.metric("Texture", soil_info['texture'])
    else:
        st.warning(f"⚠️ No soil data for Region {region}. Run: `python -m src.ingest.soil --region {region}`")

    st.divider()

    if weather_df.empty:
        st.warning(f"No weather data. Run: `python -m src.ingest.weather --region {region}`")
        st.stop()

    if monthly_df.empty:
        st.warning("No scoring data. Run: `python -m src.scoring.score_crops --region " + region + "`")
        st.stop()

    # ─── TABS ─────────────────────────────────────────────────
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "🌱 Planting Cycles",
        "🌡️ Weather",
        "🔄 Paddock Rotation",
        "📊 Monthly Scores",
        "💾 Export"
    ])

    # ─── TAB 1: PLANTING CYCLES ───────────────────────────────
    with tab1:
        st.subheader("4-Cycle Agricultural Calendar")

        has_soil = soil_info is not None

        for cycle_name, months in CYCLES.items():
            cycle_data = monthly_df[monthly_df['month_number'].isin(months)]
            if cycle_data.empty:
                continue

            # Average per crop across the cycle
            if has_soil:
                crop_avg = cycle_data.groupby(['crop', 'crop_category']).agg({
                    'final_score': 'mean',
                    'weather_score': 'mean',
                    'soil_score': 'first'
                }).reset_index()
            else:
                crop_avg = cycle_data.groupby(['crop', 'crop_category']).agg({
                    'final_score': 'mean'
                }).reset_index()
                crop_avg['weather_score'] = crop_avg['final_score']
                crop_avg['soil_score'] = 0.0

            crop_avg = crop_avg[crop_avg['final_score'] >= threshold]
            crop_avg = crop_avg.sort_values('final_score', ascending=False).head(3)

            st.markdown(f"### 🌱 {cycle_name}")
            if crop_avg.empty:
                st.info("No crops above threshold. Recommendation: **Fallow or cover crop**")
            else:
                display_df = crop_avg.copy()
                display_df['rank'] = ["🏆 Best", "🥈 Alt 1", "🥉 Alt 2"][:len(display_df)]
                display_df = display_df.rename(columns={
                    'crop': 'Crop',
                    'crop_category': 'Category',
                    'final_score': 'Final Score',
                    'weather_score': 'Weather (W)',
                    'soil_score': 'Soil (S)'
                })

                if has_soil:
                    st.dataframe(
                        display_df[['rank', 'Crop', 'Category', 'Final Score', 'Weather (W)', 'Soil (S)']],
                        width="stretch",
                        hide_index=True,
                        column_config={
                            "Final Score": st.column_config.ProgressColumn(
                                "Final Score", min_value=0, max_value=10, format="%.1f"
                            )
                        }
                    )
                else:
                    st.dataframe(
                        display_df[['rank', 'Crop', 'Category', 'Final Score']],
                        width="stretch",
                        hide_index=True,
                        column_config={
                            "Final Score": st.column_config.ProgressColumn(
                                "Final Score", min_value=0, max_value=10, format="%.1f"
                            )
                        }
                    )

                # Rotation note for the top crop
                top_cat = crop_avg.iloc[0]['crop_category']
                st.caption(f"🔄 Rotation: {ROTATION_RULES.get(top_cat, 'Consider fallow')}")

    # ─── TAB 2: WEATHER ───────────────────────────────────────
    with tab2:
        st.subheader("Temperature & Rainfall Patterns")

        weather_df['time'] = pd.to_datetime(weather_df['time'])
        weather_df['month'] = weather_df['time'].dt.month_name()
        weather_df['avg_temp'] = (weather_df['temperature_2m_max'] + weather_df['temperature_2m_min']) / 2

        monthly_weather = weather_df.groupby('month').agg({
            'avg_temp': 'mean',
            'precipitation_sum': 'sum'
        }).reset_index()

        month_order = ['January', 'February', 'March', 'April', 'May', 'June',
                      'July', 'August', 'September', 'October', 'November', 'December']
        monthly_weather['month'] = pd.Categorical(monthly_weather['month'], categories=month_order, ordered=True)
        monthly_weather = monthly_weather.sort_values('month')

        col1, col2 = st.columns(2)
        with col1:
            fig_temp = px.line(
                monthly_weather, x='month', y='avg_temp', markers=True,
                title="Average Monthly Temperature",
                labels={'avg_temp': 'Temperature (°C)', 'month': 'Month'}
            )
            fig_temp.update_layout(height=350)
            st.plotly_chart(fig_temp, width="stretch")

        with col2:
            fig_rain = px.bar(
                monthly_weather, x='month', y='precipitation_sum',
                title="Monthly Rainfall",
                labels={'precipitation_sum': 'Rainfall (mm)', 'month': 'Month'}
            )
            fig_rain.update_layout(height=350)
            st.plotly_chart(fig_rain, width="stretch")

    # ─── TAB 3: PADDOCK ROTATION ──────────────────────────────
    with tab3:
        st.subheader("3-Year Paddock Rotation Plan")

        cycle_tops = []
        for cycle_name, months in CYCLES.items():
            cycle_data = monthly_df[monthly_df['month_number'].isin(months)]
            if cycle_data.empty:
                continue
            crop_avg = cycle_data.groupby(['crop', 'crop_category'])['final_score'].mean().reset_index()
            crop_avg = crop_avg[crop_avg['final_score'] >= threshold]
            if not crop_avg.empty:
                top = crop_avg.sort_values('final_score', ascending=False).iloc[0]
                cycle_tops.append({
                    'cycle': cycle_name.split(':')[0],
                    'crop': top['crop'],
                    'category': top['crop_category'],
                    'score': round(top['final_score'], 2)
                })

        if len(cycle_tops) < 3:
            st.info("Not enough viable cycles to build a full paddock rotation plan.")
        else:
            unique_crops = []
            seen = set()
            for c in cycle_tops:
                if c['crop'] not in seen and len(unique_crops) < 3:
                    unique_crops.append(c['crop'])
                    seen.add(c['crop'])

            if len(unique_crops) < 3:
                st.info("Need at least 3 distinct crops for a paddock rotation.")
            else:
                paddock_rows = []
                for i in range(3):
                    rotated = unique_crops[i:] + unique_crops[:i]
                    paddock_rows.append({
                        'Paddock': f'Paddock {i+1}',
                        'Year 1': rotated[0],
                        'Year 2': rotated[1],
                        'Year 3': rotated[2]
                    })
                st.dataframe(pd.DataFrame(paddock_rows), width="stretch", hide_index=True)
                st.caption("🔄 Each paddock rotates through the top 3 crops over 3 years to maintain soil health.")

    # ─── TAB 4: MONTHLY SCORES ────────────────────────────────
    with tab4:
        st.subheader("Detailed Monthly Scores")

        month_order = ['January', 'February', 'March', 'April', 'May', 'June',
                      'July', 'August', 'September', 'October', 'November', 'December']
        selected_month = st.selectbox("Filter by Month:", ["All"] + month_order)

        filtered = monthly_df[monthly_df['final_score'] >= threshold].copy()

        if selected_month != "All":
            filtered = filtered[filtered['month'] == selected_month]

        if soil_info is not None:
            st.dataframe(
                filtered[['month', 'crop', 'crop_category', 'final_score', 'weather_score', 'soil_score', 'avg_temp', 'avg_rain']],
                width="stretch",
                hide_index=True,
                column_config={
                    "final_score": st.column_config.ProgressColumn(
                        "Final Score", min_value=0, max_value=10, format="%.1f"
                    )
                }
            )
        else:
            st.dataframe(
                filtered[['month', 'crop', 'crop_category', 'final_score', 'avg_temp', 'avg_rain']],
                width="stretch",
                hide_index=True,
                column_config={
                    "final_score": st.column_config.ProgressColumn(
                        "Final Score", min_value=0, max_value=10, format="%.1f"
                    )
                }
            )

    # ─── TAB 5: EXPORT ────────────────────────────────────────
    with tab5:
        st.subheader("Download Reports")

        # Cycle summary CSV
        cycle_summary = []
        for cycle_name, months in CYCLES.items():
            cycle_data = monthly_df[monthly_df['month_number'].isin(months)]
            if cycle_data.empty:
                continue
            crop_avg = cycle_data.groupby(['crop', 'crop_category']).agg({
                'final_score': 'mean',
                'weather_score': 'mean',
                'soil_score': 'first'
            }).reset_index()
            crop_avg['cycle'] = cycle_name
            cycle_summary.append(crop_avg)

        if cycle_summary:
            cycle_df = pd.concat(cycle_summary)
            csv_cycles = cycle_df.to_csv(index=False)
            st.download_button(
                label="📥 Download Cycle Recommendations (CSV)",
                data=csv_cycles,
                file_name=f"cycle_recommendations_region{region}_{year}.csv",
                mime="text/csv"
            )

        csv_monthly = monthly_df.to_csv(index=False)
        st.download_button(
            label="📥 Download Full Monthly Scores (CSV)",
            data=csv_monthly,
            file_name=f"monthly_scores_region{region}_{year}.csv",
            mime="text/csv"
        )

except Exception as e:
    st.error(f"Error loading data: {e}")
    st.info("Make sure you've run the weather fetcher and scoring engine first.")
