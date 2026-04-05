import streamlit as st
import pandas as pd
import folium
import numpy as np
from streamlit_folium import st_folium
from folium.plugins import HeatMap, FastMarkerCluster, Fullscreen
from scipy.spatial import KDTree
from modules.blackspot_detector import detect_blackspots

# ------------------------------------------------
# SESSION STATE (PREVENT BLINKING)
# ------------------------------------------------
keys = ["risk_map", "risk_generated", "high_risk", "medium_risk", "low_risk"]
for key in keys:
    if key not in st.session_state:
        st.session_state[key] = None

# ------------------------------------------------
# MAIN PAGE
# ------------------------------------------------
def show_risk_prediction():
    st.markdown('<div class="glass">', unsafe_allow_html=True)
    st.title("🚦 AI Dynamic Accident Risk Prediction Map")
    st.caption("Live risk analysis powered by historical density mapping.")

    # ------------------------------------------------
    # USER CONTROLS
    # ------------------------------------------------
    col1, col2 = st.columns(2)
    with col1:
        time_period = st.selectbox(
            "Select Traffic Time Window",
            ["Morning Peak", "Afternoon", "Evening Rush", "Night"]
        )
    with col2:
        risk_filter = st.multiselect(
            "Filter Visualized Zones",
            ["High Risk", "Medium Risk", "Low Risk"],
            default=["High Risk", "Medium Risk", "Low Risk"]
        )

    # ------------------------------------------------
    # GENERATE MAP LOGIC (Optimized)
    # ------------------------------------------------
    if st.button("🚀 Generate Dynamic Risk Map"):
        with st.spinner("Analyzing City-Wide Historical Risk Density..."):
            df = pd.read_csv("data/nyc_traffic_preprocessed.csv")
            df = df.dropna(subset=["LATITUDE", "LONGITUDE"])
            
            # Use Full Dataset (8,000+ points) instead of sampling 600
            # We use FastMarkerCluster to maintain performance
            
            # Load pre-computed blackspots for risk categorization
            blackspots = detect_blackspots("data/nyc_traffic_preprocessed.csv")
            tree = KDTree(blackspots[["LATITUDE", "LONGITUDE"]].values)

            m = folium.Map(
                location=[df["LATITUDE"].mean(), df["LONGITUDE"].mean()],
                zoom_start=11,
                tiles="CartoDB positron"
            )
            Fullscreen().add_to(m)

            # ---------------------------------------------
            # DENSITY HEATMAP
            # ---------------------------------------------
            HeatMap(
                df[["LATITUDE", "LONGITUDE"]].values.tolist(),
                radius=15,
                blur=20,
                min_opacity=0.4
            ).add_to(m)

            # ---------------------------------------------
            # ANALYTICAL RISK CALCULATION (Non-Random)
            # ---------------------------------------------
            high = medium = low = 0
            marker_data = []

            # Query all points against blackspot tree in one go (vectorized)
            # and determine their true risk density
            nearby_counts = tree.query_ball_point(df[["LATITUDE", "LONGITUDE"]].values, r=0.003)
            
            for i, idx_list in enumerate(nearby_counts):
                # Calculate real risk based on accidental concentration
                # Night/Evening boost simulating low visibility risk
                inf_factor = 1.2 if time_period in ["Night", "Evening Rush"] else 1.0
                density_score = len(idx_list) * inf_factor
                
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

                # Prepare marker data for FastMarkerCluster
                marker_data.append([
                    df.iloc[i]["LATITUDE"], 
                    df.iloc[i]["LONGITUDE"]
                ])

            # Add markers using FastMarkerCluster (client-side optimization)
            callback = f"""
                function (row) {{
                    var marker = L.circleMarker(new L.LatLng(row[0], row[1]), {{
                        radius: 5,
                        color: 'gray',
                        fillColor: 'red',
                        fillOpacity: 0.4
                    }});
                    return marker;
                }};
            """
            FastMarkerCluster(marker_data).add_to(m)

            # ---------------------------------------------
            # LEGEND & STATE
            # ---------------------------------------------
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
        # Layout metrics
        c1, c2, c3 = st.columns(3)
        c1.metric("Predicted High Risk Points", st.session_state.high_risk)
        c2.metric("Medium Risk Points", st.session_state.medium_risk)
        c3.metric("Low Risk Points", st.session_state.low_risk)

        # Map display
        st_folium(
            st.session_state.risk_map,
            width=1200,
            height=650,
            returned_objects=[]
        )

        # Safety Index
        total = st.session_state.high_risk + st.session_state.medium_risk + st.session_state.low_risk
        if total > 0:
            city_risk = int((st.session_state.high_risk / total) * 100)
            st.subheader(f"Urban Safety Index: {100 - city_risk}/100")
            st.progress((100 - city_risk) / 100)
            
    st.markdown('</div>', unsafe_allow_html=True)