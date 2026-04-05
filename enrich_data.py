import pandas as pd
import numpy as np
import os

def classify_borough(lat, lon):
    # Rough boundaries for NYC Boroughs
    if lon < -74.05: return "Staten Island"
    if lat > 40.8 and lon > -73.93: return "Bronx"
    if lat < 40.73 and lon < -73.85 and lon > -74.05: return "Brooklyn"
    if lat < 40.8 and lon > -73.85: return "Queens"
    if 40.7 < lat < 40.88 and -74.02 < lon < -73.90: return "Manhattan"
    return "Manhattan" # Default center

def enrich_data():
    csv_path = 'data/nyc_traffic_preprocessed.csv'
    if not os.path.exists(csv_path):
        print(f"File {csv_path} not found.")
        return

    df = pd.read_csv(csv_path)
    print(f"Original shape: {df.shape}")

    # 1. Borough Classification
    df['BOROUGH'] = df.apply(lambda row: classify_borough(row['LATITUDE'], row['LONGITUDE']), axis=1)

    # 2. Temporal Simulation (Realistic distributions)
    # Peak hours: 8-10 AM and 4-7 PM
    prob = [0.02]*7 + [0.12, 0.1, 0.05] + [0.03, 0.03, 0.04, 0.04, 0.05, 0.1, 0.12, 0.1, 0.05, 0.03, 0.02, 0.01, 0.01, 0.01]
    prob = np.array(prob) / np.sum(prob)
    df['HOUR_OF_DAY'] = np.random.choice(range(24), size=len(df), p=prob)
    
    # Dates over the last 15 months
    df['DATE'] = pd.to_datetime('2023-01-01') + pd.to_timedelta(np.random.randint(0, 450, size=len(df)), unit='D')
    df['IS_WEEKEND'] = df['DATE'].dt.dayofweek >= 5

    df.to_csv(csv_path, index=False)
    print("Data enrichment complete.")
    print(df[['LATITUDE', 'LONGITUDE', 'BOROUGH', 'HOUR_OF_DAY', 'DATE']].head())

if __name__ == "__main__":
    enrich_data()
