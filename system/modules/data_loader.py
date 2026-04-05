import pandas as pd
import requests
from datetime import datetime, timedelta
import streamlit as st
import numpy as np

@st.cache_data(ttl=3600)  # Refresh API every hour
def fetch_live_data(days=2):
    """Fetches the latest collision data from NYC Open Data API (Socrata)."""
    cutoff_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%dT00:00:00')
    # NYC Crash Dataset ID: h9gi-nx95
    url = f"https://data.cityofnewyork.us/resource/h9gi-nx95.json?$where=crash_date >= '{cutoff_date}'"
    
    try:
        response = requests.get(url, timeout=10)
        if response.status_code == 200:
            data = response.json()
            if not data:
                return pd.DataFrame()
            return pd.DataFrame(data)
    except Exception as e:
        st.warning(f"⚠️ Live API Sync failed (using historical baseline only): {e}")
    return pd.DataFrame()

def preprocess_live_data(pdf):
    """Maps NYC API fields to the existing CSV schema used in the dashboard."""
    if pdf.empty:
        return pd.DataFrame()
    
    # 1. Rename core fields to match CSV
    pdf = pdf.rename(columns={
        'crash_date': 'DATE',
        'latitude': 'LATITUDE',
        'longitude': 'LONGITUDE',
        'borough': 'BOROUGH'
    })
    
    # 2. Coordinate Cleanup
    pdf['LATITUDE'] = pd.to_numeric(pdf['LATITUDE'], errors='coerce')
    pdf['LONGITUDE'] = pd.to_numeric(pdf['LONGITUDE'], errors='coerce')
    pdf = pdf.dropna(subset=['LATITUDE', 'LONGITUDE'])
    
    # 3. Date & Hour Formatting
    pdf['DATE'] = pd.to_datetime(pdf['DATE']).dt.strftime('%Y-%m-%d')
    # Safely convert time to hour
    pdf['HOUR_OF_DAY'] = pd.to_datetime(pdf['crash_time'], format='%H:%M').dt.hour
    
    # 4. Feature Synthesis (Combining factors for NLP/Analytics)
    factors = ['contributing_factor_vehicle_1', 'contributing_factor_vehicle_2']
    # Merge factors into 'text_features'
    pdf['text_features'] = pdf[factors].fillna('unspecified').agg(' '.join, axis=1).str.strip().str.lower()
    
    # 5. Schema Alignment (Flags)
    # Binary flags for simplicity in live data
    flags = ['speeding', 'signal_violation', 'careless_driving', 'reckless_driving', 'aggressive_driving', 'unknown_violation']
    for f in flags:
        pdf[f] = 0 # Default to 0, actual prediction would happen in the classifier module
        
    # 6. Night Time Flag (8PM - 5AM)
    pdf['IS_NIGHT_TIME'] = (pdf['HOUR_OF_DAY'] >= 20) | (pdf['HOUR_OF_DAY'] <= 5)
    
    # Return matched columns
    cols = ['DATE', 'HOUR_OF_DAY', 'LATITUDE', 'LONGITUDE', 'BOROUGH', 'text_features', 'IS_NIGHT_TIME'] + flags
    return pdf[cols]

@st.cache_data(show_spinner="🗂️ Syncing 1.8M Records + Live API...")
def get_unified_data():
    """The master loader: CSV Baseline + API Delta."""
    # A. Load Historical Baseline
    try:
        csv_df = pd.read_csv("data/nyc_traffic_preprocessed.csv")
    except:
        # Fallback if CSV is missing
        csv_df = pd.DataFrame()

    # B. Fetch Live Delta (Last 48 hours)
    live_raw = fetch_live_data(days=2)
    live_df = preprocess_live_data(live_raw)
    
    # C. Merge & Deduplicate
    if not live_df.empty:
        unified = pd.concat([csv_df, live_df])
        # Deduplicate based on coordinates and time to keep unique events
        unified = unified.drop_duplicates(subset=['LATITUDE', 'LONGITUDE', 'DATE', 'HOUR_OF_DAY'], keep='last')
        return unified
    
    return csv_df

if __name__ == "__main__":
    # Internal test
    print("🚀 Running Data Engine Manual Sync...")
    df = get_unified_data()
    print(f"📊 Unified Dataset Size: {len(df)} rows.")
    print("✅ Sync Test Complete.")
