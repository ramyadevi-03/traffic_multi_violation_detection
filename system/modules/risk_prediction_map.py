import streamlit as st
import pandas as pd
import folium
import numpy as np
from streamlit_folium import st_folium
from folium.plugins import HeatMap, FastMarkerCluster, Fullscreen
from scipy.spatial import KDTree
from modules.blackspot_detector import detect_blackspots
from modules.data_loader import get_unified_data

def show_risk_prediction():
    # ------------------------------------------------
    # SESSION STATE (PREVENT BLINKING)
    # ------------------------------------------------
    keys = ["risk_map", "risk_generated", "high_risk", "medium_risk", "low_risk"]
    for key in keys:
        if key not in st.session_state:
            st.session_state[key] = None

    st.markdown('<div class="glass">', unsafe_allow_html=True)
    st.title("🚦 AI Dynamic Accident Risk Prediction Map")
    st.caption("Live city-wide risk analysis powered by Unified Traffic Data.")

    col1, col2 = st.columns(2)
    with col2:
        risk_filter = st.multiselect(
            "Filter Visualized Zones",
            ["High Risk", "Medium Risk", "Low Risk"],
            default=["High Risk", "Medium Risk", "Low Risk"]
        )

    # ------------------------------------------------
    # GENERATE MAP LOGIC (Unified API + CSV)
    # ------------------------------------------------
    if st.button("🚀 Generate Dynamic Risk Map"):
        with st.spinner("Analyzing City-Wide Hazard Density (Live Sync)..."):
            # A. Load Unified Dataset
            df = get_unified_data()
            df = df.dropna(subset=["LATITUDE", "LONGITUDE"])
            
            # B. Detect Blackspots using Live Data
            blackspots = detect_blackspots(df)
            tree = KDTree(blackspots[["LATITUDE", "LONGITUDE"]].values)

            # C. Initialize Map
            m = folium.Map(
                location=[df["LATITUDE"].mean(), df["LONGITUDE"].mean()],
                zoom_start=11,
                tiles="CartoDB positron"
            )
            Fullscreen().add_to(m)

            # D. Density Heatmap
            HeatMap(
                df[["LATITUDE", "LONGITUDE"]].values.tolist(),
                radius=15,
                blur=20,
                min_opacity=0.4
            ).add_to(m)

            # E. Risk Calculation logic
            high = medium = low = 0
            marker_data = []

            # Query all points against blackspot tree
            nearby_counts = tree.query_ball_point(df[["LATITUDE", "LONGITUDE"]].values, r=0.003)
            
            for i, idx_list in enumerate(nearby_counts):
                # Calculate real risk based on accidental concentration
                density_score = len(idx_list)
                
                if density_score > 3:
                    label, color = "High Risk", "red"
                    if "High Risk" in risk_filter: high += 1
                    else: continue
                elif density_score > 1:
                    label, color = "Medium Risk", "orange"
                    if "Medium Risk" in risk_filter: medium += 1
                    else: continue
                else:
                    label, color = "Low Risk", "green"
                    if "Low Risk" in risk_filter: low += 1
                    else: continue

                marker_data.append([df.iloc[i]["LATITUDE"], df.iloc[i]["LONGITUDE"]])

            FastMarkerCluster(marker_data).add_to(m)

            # Legend
            legend_html = f'''
                 <div style="position: fixed; bottom: 50px; left: 50px; width: 160px; height: 110px; 
                 background-color: white; border:2px solid grey; z-index:9999; font-size:14px;
                 padding: 10px; border-radius: 10px; box-shadow: 2px 2px 5px rgba(0,0,0,0.2);">
                 <b>Risk Density</b><br>
                 &nbsp;🔴 High Potential<br>
                 &nbsp;🟠 Moderate Risk<br>
                 &nbsp;🟢 Low Risk Zone<br>
                 &nbsp;🔥 Density Heatmap
                 </div>
            '''
            m.get_root().html.add_child(folium.Element(legend_html))

            st.session_state.risk_map = m
            st.session_state.high_risk = high
            st.session_state.medium_risk = medium
            st.session_state.low_risk = low
            st.session_state.risk_generated = True

    # ------------------------------------------------
    # DISPLAY RESULTS
    # ------------------------------------------------
    if st.session_state.risk_generated:
        c1, c2, c3 = st.columns(3)
        c1.metric("Predicted High Risk Points", st.session_state.high_risk)
        c2.metric("Medium Risk Points", st.session_state.medium_risk)
        c3.metric("Low Risk Points", st.session_state.low_risk)

        st_folium(
            st.session_state.risk_map,
            width=1200,
            height=650,
            returned_objects=[]
        )

        total = st.session_state.high_risk + st.session_state.medium_risk + st.session_state.low_risk
        if total > 0:
            city_risk = int((st.session_state.high_risk / total) * 100)
            st.subheader(f"Urban Safety Index: {100 - city_risk}/100")
            st.progress((100 - city_risk) / 100)
            
    st.markdown('</div>', unsafe_allow_html=True)