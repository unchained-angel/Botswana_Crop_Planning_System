import streamlit as st
import duckdb
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from pathlib import Path

# Page config
st.set_page_config(
    page_title="ITNA — Botswana Crop Planner",
    page_icon="🌾",
    layout="wide"
)

# Title
st.title("🌾 ITNA — Crop Suitability Analysis")
st.markdown("**Botswana Regional Agricultural Planning Tool**")

# Sidebar: Region selector
st.sidebar.header(" Configuration")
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

# Connect to database
db_path = "data/crop_data.duckdb"

try:
    con = duckdb.connect(db_path, read_only=True)
    
    # Get region info
    region_df = con.sql(f"SELECT * FROM regions WHERE region_id = '{region}'").fetchdf()
    
    if region_df.empty:
        st.error("Region not found. Run seed script first.")
        st.stop()
    
    region_info = region_df.iloc[0]
    
    # Display region header
    st.subheader(f"Region {region}: {region_info['region_name']}")
    st.markdown(f"**Districts:** {region_info['districts']}")
    st.markdown(f"**Climate Zone:** {region_info['koppen_code']}")
    
    # Try to get soil data
    try:
        soil_df = con.sql(f"SELECT * FROM soil_data WHERE region_id = '{region}'").fetchdf()
        if not soil_df.empty:
            soil = soil_df.iloc[0]
            col1, col2, col3, col4 = st.columns(4)
            col1.metric("pH", f"{soil['ph']:.1f}")
            col2.metric("Sand", f"{soil['sand_pct']:.0f}%")
            col3.metric("Clay", f"{soil['clay_pct']:.0f}%")
            col4.metric("Texture", soil['texture'])
    except:
        pass
    
    st.divider()
    
    # Check if weather data exists
    weather_df = con.sql("SELECT * FROM weather").fetchdf()
    
    if weather_df.empty:
        st.warning(f"⚠️ No weather data for {year}. Run: `python -m src.ingest.weather --region {region}`")
        st.stop()
    
    # Get monthly recommendations
    monthly_df = con.sql(f"""
        SELECT * FROM monthly_recommendations 
        WHERE month_number IN (1,2,3,4,5,6,7,8,9,10,11,12)
        ORDER BY month_number, final_score DESC
    """).fetchdf()
    
    if monthly_df.empty:
        st.warning("No scoring data available. Run the scoring engine first.")
        st.stop()
    
    # Tab layout
    tab1, tab2, tab3, tab4 = st.tabs(["📅 Planting Calendar", "🌡️ Weather Charts", "🔄 Crop Rotation", " Monthly Scores"])
    
    with tab1:
        st.subheader("Best Crops by Month")
        
        # Create pivot table for calendar view
        calendar_df = monthly_df.pivot_table(
            index='month',
            columns='crop',
            values='final_score',
            aggfunc='first'
        ).fillna(0)
        
        # Filter by threshold
        calendar_df = calendar_df[calendar_df >= threshold]
        
        # Display as heatmap
        fig = px.imshow(
            calendar_df.T,
            aspect="auto",
            color_continuous_scale="RdYlGn",
            range_color=[threshold, 10],
            labels=dict(x="Month", y="Crop", color="Score"),
            title=f"Monthly Crop Suitability Scores (Threshold: {threshold})"
        )
        fig.update_layout(height=500)
        st.plotly_chart(fig, use_container_width=True)
        
        # Top 3 per month table
        st.subheader("Top 3 Crops per Month")
        top_crops = monthly_df.groupby('month').apply(
            lambda x: x.nlargest(3, 'final_score')[['crop', 'final_score', 'crop_category']]
        ).reset_index(drop=True)
        
        st.dataframe(
            top_crops,
            use_container_width=True,
            hide_index=True
        )
    
    with tab2:
        st.subheader("Temperature & Rainfall Patterns")
        
        # Prepare weather data for charts
        weather_df['time'] = pd.to_datetime(weather_df['time'])
        weather_df['month'] = weather_df['time'].dt.month_name()
        weather_df['avg_temp'] = (weather_df['temperature_2m_max'] + weather_df['temperature_2m_min']) / 2
        
        # Monthly averages
        monthly_weather = weather_df.groupby('month').agg({
            'avg_temp': 'mean',
            'precipitation_sum': 'sum'
        }).reset_index()
        
        # Order months correctly
        month_order = ['January', 'February', 'March', 'April', 'May', 'June', 
                      'July', 'August', 'September', 'October', 'November', 'December']
        monthly_weather['month'] = pd.Categorical(monthly_weather['month'], categories=month_order, ordered=True)
        monthly_weather = monthly_weather.sort_values('month')
        
        col1, col2 = st.columns(2)
        
        with col1:
            fig_temp = px.line(
                monthly_weather,
                x='month',
                y='avg_temp',
                markers=True,
                title="Average Monthly Temperature",
                labels={'avg_temp': 'Temperature (°C)', 'month': 'Month'}
            )
            fig_temp.update_layout(height=350)
            st.plotly_chart(fig_temp, use_container_width=True)
        
        with col2:
            fig_rain = px.bar(
                monthly_weather,
                x='month',
                y='precipitation_sum',
                title="Monthly Rainfall",
                labels={'precipitation_sum': 'Rainfall (mm)', 'month': 'Month'}
            )
            fig_rain.update_layout(height=350)
            st.plotly_chart(fig_rain, use_container_width=True)
    
    with tab3:
        st.subheader("3-Year Paddock Rotation Plan")
        
        # Get cycle recommendations
        cycle_df = con.sql(f"""
            SELECT DISTINCT cycle, crop, crop_category 
            FROM monthly_recommendations
            WHERE final_score >= {threshold}
        """).fetchdf()
        
        if not cycle_df.empty:
            # Simple rotation visualization
            st.markdown("**Suggested Rotation Pattern:**")
            
            # Get top crop per cycle
            top_per_cycle = monthly_df.groupby('month_number').apply(
                lambda x: x.nlargest(1, 'final_score')[['crop', 'crop_category']]
            ).reset_index()
            
            st.dataframe(
                top_per_cycle,
                use_container_width=True,
                hide_index=True
            )
            
            st.info("💡 **Tip:** Alternate between Cereals and Pulses to maintain soil nitrogen levels.")
        else:
            st.warning("No crops meet the threshold for rotation planning.")
    
    with tab4:
        st.subheader("Detailed Monthly Scores")
        
        # Filter and display
        filtered_df = monthly_df[monthly_df['final_score'] >= threshold]
        
        st.dataframe(
            filtered_df[['month', 'crop', 'crop_category', 'final_score', 'weather_score', 'soil_score']],
            use_container_width=True,
            hide_index=True
        )
        
        # Download button
        csv = filtered_df.to_csv(index=False)
        st.download_button(
            label="📥 Download as CSV",
            data=csv,
            file_name=f"crop_scores_region{region}_{year}.csv",
            mime="text/csv"
        )
    
    con.close()
    
except Exception as e:
    st.error(f"Error loading data: {e}")
    st.info("Make sure you've run the weather fetcher and scoring engine first.")
