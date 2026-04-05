import streamlit as st
import streamlit.components.v1 as components
import folium
from geopy.geocoders import Nominatim
import osmnx as ox
import networkx as nx
import pandas as pd
import numpy as np
import os
from folium.plugins import HeatMap, MarkerCluster, AntPath, Fullscreen, MiniMap
from modules.blackspot_detector import detect_blackspots
from modules.data_loader import get_unified_data
from ui_config import apply_global_style
from scipy.spatial import KDTree

# Apply branding
apply_global_style()

geolocator = Nominatim(user_agent="traffic_ai_optimizer")

# ------------------------------------------------
# OPTIMIZED DATA LOADING (Pre-calculating weights)
# ------------------------------------------------

@st.cache_data
def load_accident_data():
    """Loads and caches cleaned accident data (Unified CSV + API)."""
    df = get_unified_data()
    return df.dropna(subset=["LATITUDE", "LONGITUDE"])

@st.cache_data
def load_blackspots():
    """Loads and caches blackspot locations using the unified dataset."""
    df = get_unified_data()
    return detect_blackspots(df)

@st.cache_resource
def load_optimized_graph(v="v3.0_NUCLEAR"):
    """
    Loads and pre-calculates weights. v3.0: NUCLEAR RESET + CRS Anchor.
    """
    # --- ROBUST PATH DISCOVERY ---
    target = "road_network.graphml"
    graph_path = None
    
    search_dirs = [
        os.getcwd(),                                      
        os.path.dirname(os.path.abspath(__file__)),       
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 
    ]
    
    for s_dir in search_dirs:
        potential = os.path.join(s_dir, target)
        if os.path.exists(potential):
            graph_path = potential
            break
            
    if not graph_path:
        st.error(f"❌ CRITICAL ERROR: '{target}' not found.")
        return None

    G = ox.load_graphml(graph_path)
    
    # 🌍 Force CRS (Coordinate Reference System) to avoid KeyError: 'crs'
    if "crs" not in G.graph:
        G.graph["crs"] = "epsg:4326"
    
    G = ox.add_edge_speeds(G)
    G = ox.add_edge_travel_times(G)
    
    blackspots = load_blackspots()
    
    # Initialize weights
    for u, v_key, k, data in G.edges(keys=True, data=True):
        length = data.get("length", 1)
        travel_time = data.get("travel_time", length / 11)
        
        # 🚗 Safe Strategy: Penalize highways/primary roads to force detours
        road_type = data.get("highway", "")
        if isinstance(road_type, list): road_type = road_type[0]
        
        type_mult = 1.0
        if road_type in ["motorway", "trunk", "primary", "secondary"]:
            type_mult = 3.0 # Prefer quiet residential streets for Safe mode
            
        data["weight_safe"] = length * type_mult
        data["weight_balanced"] = length * (1.0 + (type_mult - 1.0)/2)
        data["travel_time"] = travel_time

    # Find nodes within 500m of blackspots
    node_data = pd.DataFrame.from_dict(dict(G.nodes(data=True)), orient='index')
    node_tree = KDTree(node_data[['y', 'x']].values)
    radius_deg = 0.0045 # ~500m

    for _, row in blackspots.iterrows():
        risk = row["Risk_Level"]
        indices = node_tree.query_ball_point([row["LATITUDE"], row["LONGITUDE"]], r=radius_deg)
        nearby_nodes = node_data.index[indices]
        
        # Massive penalties
        safe_mult = 100 if risk == "HIGH RISK" else 50 if risk == "MEDIUM RISK" else 20
        bal_mult = 20 if risk == "HIGH RISK" else 10 if risk == "MEDIUM RISK" else 5
        
        for node in nearby_nodes:
            for neighbor in G.neighbors(node):
                for key in G[node][neighbor]:
                    G[node][neighbor][key]["weight_safe"] *= safe_mult
                    G[node][neighbor][key]["weight_balanced"] *= bal_mult

    return G

# ------------------------------------------------
# GEOSPATIAL UTILS
# ------------------------------------------------

def get_coordinates(place):
    """Converts address to coordinates."""
    try:
        loc = geolocator.geocode(place)
        return (loc.latitude, loc.longitude) if loc else None
    except:
        return None

def calculate_distance(G, route):
    """Calculates total route distance in km."""
    return sum(G.get_edge_data(u, v)[0]["length"] for u, v in zip(route[:-1], route[1:])) / 1000

def estimate_travel_time(G, route):
    """Calculates total travel time in minutes based on real edge speeds."""
    total_seconds = sum(G.get_edge_data(u, v)[0].get("travel_time", 0) for u, v in zip(route[:-1], route[1:]))
    return total_seconds / 60

def generate_directions(G, route):
    """Generates human-readable turn-by-turn directions."""
    steps = []
    for u, v in zip(route[:-1], route[1:]):
        edge = G.get_edge_data(u, v)[0]
        name = edge.get("name", "Unnamed Road")
        if isinstance(name, list): name = name[0]
        length = edge.get("length", 0) / 1000
        steps.append(f"Continue on {name} for {length:.2f} km")
    return steps

def get_color(risk):
    """Color coding for map markers."""
    return "#FF3B30" if risk == "HIGH RISK" else "#FF9500" if risk == "MEDIUM RISK" else "#34C759"

# ------------------------------------------------
# ROUTE GENERATION (Differentiated)
# ------------------------------------------------

def generate_routes(start_coord, end_coord):
    """Finds 3 distinct routes using Safe/Balanced/Fast weightings."""
    G = load_optimized_graph()
    
    orig = ox.distance.nearest_nodes(G, start_coord[1], start_coord[0])
    dest = ox.distance.nearest_nodes(G, end_coord[1], end_coord[0])

    # Distinct weight algorithms
    route_safe = nx.shortest_path(G, orig, dest, weight="weight_safe")
    route_balanced = nx.shortest_path(G, orig, dest, weight="weight_balanced")
    route_fast = nx.shortest_path(G, orig, dest, weight="travel_time")

    return G, route_safe, route_balanced, route_fast

# ------------------------------------------------
# MAP RENDERING
# ------------------------------------------------

def plot_route(G, route, start_coord, end_coord, blackspots, show_heatmap=True):
    """Renders Folium map and calculates risk using Hazard Zone awareness."""
    m = folium.Map(location=start_coord, zoom_start=13, tiles="CartoDB positron")
    Fullscreen().add_to(m)
    MiniMap().add_to(m)

    route_coords = [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in route]
    
    folium.PolyLine(route_coords, color="black", weight=6, opacity=0.3).add_to(m)
    AntPath(route_coords, color="#0066FF", weight=6).add_to(m)
    folium.Marker(start_coord, icon=folium.Icon(color="green", icon="play")).add_to(m)
    folium.Marker(end_coord, icon=folium.Icon(color="red", icon="stop")).add_to(m)

    marker_cluster = MarkerCluster().add_to(m)
    for _, row in blackspots.iterrows():
        folium.CircleMarker(
            [row["LATITUDE"], row["LONGITUDE"]],
            radius=4,
            color=get_color(row["Risk_Level"]),
            fill=True,
            popup=f"Risk: {row['Risk_Level']}"
        ).add_to(marker_cluster)

    if show_heatmap:
        df = load_accident_data()
        HeatMap(df[["LATITUDE", "LONGITUDE"]].values.tolist(), radius=10).add_to(m)

    # Risk score based on Hazard Zone proximity
    tree = KDTree(blackspots[["LATITUDE", "LONGITUDE"]].values)
    high = medium = 0
    nearby_indices = tree.query_ball_point(route_coords, r=0.003)
    unique_nearby_idx = set([idx for sublist in nearby_indices for idx in sublist])
    
    for idx in unique_nearby_idx:
        risk = blackspots.iloc[idx]["Risk_Level"]
        if risk == "HIGH RISK": high += 1
        elif risk == "MEDIUM RISK": medium += 1

    safe_count = len(route_coords) - (high + medium)
    risk_score = min((high * 5) + (medium * 2), 100)

    return m._repr_html_(), risk_score, high, medium, safe_count

# ------------------------------------------------
# MAIN UI CONTROLLER
# ------------------------------------------------

def show_safe_route():
    keys = [
        "route_generated", "route_map", "risk_score",
        "distance", "travel_time", "high_risk_count",
        "medium_risk_count", "safe_segments", "directions", "routes",
        "G", "bs", "sc", "dc"
    ]

    for key in keys:
        if key not in st.session_state:
            st.session_state[key] = None

    st.markdown('<div class="glass">', unsafe_allow_html=True)
    st.markdown("## 🚦 AI Safe Route Recommendation")
    st.caption("Differentiated routing: Fast (Speed-optimized) vs. Safe (Hazard-aware).")

    col_a, col_b = st.columns(2)
    with col_a:
        start = st.text_input("Start Location", key="start_loc")
    with col_b:
        dest = st.text_input("Destination", key="dest_loc")
    
    show_heatmap = st.checkbox("Show historical accident heatmap", value=True)

    if st.button("🚀 Find Optimal Routes"):
        if not start or not dest:
            st.warning("Please enter both start and destination.")
            return

        with st.spinner("Analyzing City-Wide Hazard Radii..."):
            sc = get_coordinates(start)
            dc = get_coordinates(dest)

            if not sc or not dc:
                st.error("Could not find locations. Try being more specific (e.g. NYC addresses).")
                return

            G, r_safe, r_bal, r_fast = generate_routes(sc, dc)
            bs = load_blackspots()

            st.session_state.routes = {"Safe": r_safe, "Balanced": r_bal, "Fast": r_fast}
            st.session_state.G = G
            st.session_state.bs = bs
            st.session_state.sc = sc
            st.session_state.dc = dc
            st.session_state.route_generated = True

    if st.session_state.route_generated:
        G = st.session_state.G
        bs = st.session_state.bs
        sc = st.session_state.sc
        dc = st.session_state.dc

        selected = st.radio("Choose Route Strategy:", ["Safe", "Balanced", "Fast"], horizontal=True)
        route = st.session_state.routes[selected]

        m_html, score, high, med, safe = plot_route(G, route, sc, dc, bs, show_heatmap)

        dist = calculate_distance(G, route)
        time = estimate_travel_time(G, route)
        dirs = generate_directions(G, route)

        st.markdown(f"### Results for {selected} Strategy")
        c1, c2, c3 = st.columns(3)
        c1.metric("📏 Distance", f"{dist:.2f} km")
        c2.metric("⏱ Travel Time", f"{time:.1f} min")
        c3.metric("⚠ Hazard Score", f"{score}/100", delta=-(100-score), delta_color="inverse")

        st.markdown("### 🗺 Route Safety Breakdown")
        if selected == "Safe":
            st.success(f"Shielded path: Avoided **{high}** high-risk clusters within 300m.")
        elif selected == "Fast":
            st.warning(f"Speed-focused: Prioritized highways. **{high+med}** hazards potentially on path.")

        # Comparison Table
        comparison_data = []
        for r_name in ["Safe", "Balanced", "Fast"]:
            r = st.session_state.routes[r_name]
            d = calculate_distance(G, r)
            t = estimate_travel_time(G, r)
            comparison_data.append({"Strategy": r_name, "KM": f"{d:.2f}", "Min": f"{t:.1f}"})
        st.table(comparison_data)

        components.html(m_html, height=600, scrolling=False)

        with st.expander("🧭 Directions"):
            for i, step in enumerate(dirs[:20]): st.write(f"**{i+1}.** {step}")

    st.markdown('</div>', unsafe_allow_html=True)