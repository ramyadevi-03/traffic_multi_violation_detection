import streamlit as st
import streamlit.components.v1 as components
import folium
from geopy.geocoders import Nominatim
import osmnx as ox
import networkx as nx
import pandas as pd
import numpy as np
from folium.plugins import HeatMap, MarkerCluster, AntPath, Fullscreen, MiniMap
from modules.blackspot_detector import detect_blackspots
from ui_config import apply_global_style
from scipy.spatial import KDTree

# Apply branding
apply_global_style()

# ------------------------------------------------
# SESSION STATE INITIALIZATION
# ------------------------------------------------
keys = [
    "route_generated", "route_map", "risk_score",
    "distance", "travel_time", "high_risk_count",
    "medium_risk_count", "safe_segments", "directions", "routes",
    "G", "bs", "sc", "dc"
]

for key in keys:
    if key not in st.session_state:
        st.session_state[key] = None

geolocator = Nominatim(user_agent="traffic_ai_optimizer")

# ------------------------------------------------
# OPTIMIZED DATA LOADING (Pre-calculating weights)
# ------------------------------------------------

@st.cache_data
def load_accident_data():
    """Loads and caches cleaned accident data."""
    df = pd.read_csv("data/nyc_traffic_preprocessed.csv")
    return df.dropna(subset=["LATITUDE", "LONGITUDE"])

@st.cache_data
def load_blackspots():
    """Loads and caches blackspot locations with risk levels."""
    return detect_blackspots("data/nyc_traffic_preprocessed.csv")

@st.cache_resource
def load_optimized_graph():
    """
    Loads the graph and pre-calculates safety weights for all 3 modes.
    This runs ONCE and caches the result, making route finding instant.
    """
    G = ox.load_graphml("road_network.graphml")
    blackspots = load_blackspots()
    
    # Initialize weights
    for u, v, k, data in G.edges(keys=True, data=True):
        length = data.get("length", 1)
        data["weight_safe"] = length
        data["weight_balanced"] = length
        data["weight_fast"] = length

    # Vectorized nearest node lookup for all blackspots at once
    nodes = ox.distance.nearest_nodes(G, blackspots["LONGITUDE"].values, blackspots["LATITUDE"].values)
    
    # Apply weight penalties to edges adjacent to blackspot nodes
    for i, node in enumerate(nodes):
        risk = blackspots.iloc[i]["Risk_Level"]
        
        # Penalties: High Risk (12x), Medium (8x), Low (4x) for Safe mode
        safe_mult = 12 if risk == "HIGH RISK" else 8 if risk == "MEDIUM RISK" else 4
        # Balanced mode uses softer penalties
        bal_mult = 6 if risk == "HIGH RISK" else 3 if risk == "MEDIUM RISK" else 2
        
        # Update incident edges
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

def estimate_time(distance):
    """Estimates travel time based on avg speed (40km/h)."""
    return (distance / 40) * 60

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
# ROUTE GENERATION (Optimized)
# ------------------------------------------------

def generate_routes(start_coord, end_coord):
    """Finds 3 distinct routes using pre-calculated weights."""
    G = load_optimized_graph()
    
    # Vectorized lookup for start/end
    orig = ox.distance.nearest_nodes(G, start_coord[1], start_coord[0])
    dest = ox.distance.nearest_nodes(G, end_coord[1], end_coord[0])

    # Faster Dijkstra calls on pre-weighted graph
    route_safe = nx.shortest_path(G, orig, dest, weight="weight_safe")
    route_balanced = nx.shortest_path(G, orig, dest, weight="weight_balanced")
    route_fast = nx.shortest_path(G, orig, dest, weight="weight_fast")

    return G, route_safe, route_balanced, route_fast

# ------------------------------------------------
# MAP RENDERING (KDTree Optimized)
# ------------------------------------------------

def plot_route(G, route, start_coord, end_coord, blackspots, show_heatmap=True):
    """Renders Folium map and calculates risk using KDTree for efficiency."""
    m = folium.Map(location=start_coord, zoom_start=13, tiles="CartoDB positron")
    Fullscreen().add_to(m)
    MiniMap().add_to(m)

    route_coords = [(G.nodes[n]["y"], G.nodes[n]["x"]) for n in route]
    
    # Drawing path
    folium.PolyLine(route_coords, color="black", weight=6, opacity=0.3).add_to(m)
    AntPath(route_coords, color="#0066FF", weight=6).add_to(m)
    folium.Marker(start_coord, icon=folium.Icon(color="green", icon="play")).add_to(m)
    folium.Marker(end_coord, icon=folium.Icon(color="red", icon="stop")).add_to(m)

    # Blackspot Markers (Clustered for performance)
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

    # FAST RISK CALCULATION using KDTree
    # Previous nesting O(N*M) was very slow. This O(N log M) is near instant.
    tree = KDTree(blackspots[["LATITUDE", "LONGITUDE"]].values)
    high = medium = 0
    
    # 0.005 is approx 500 meters search radius
    nearby_indices = tree.query_ball_point(route_coords, r=0.005)
    
    # Flatten and find unique blackspots near the route
    unique_nearby_idx = set([idx for sublist in nearby_indices for idx in sublist])
    
    for idx in unique_nearby_idx:
        risk = blackspots.iloc[idx]["Risk_Level"]
        if risk == "HIGH RISK": high += 1
        elif risk == "MEDIUM RISK": medium += 1

    safe_count = len(route_coords) - (high + medium)
    risk_score = min((high * 4) + (medium * 2), 100)

    return m._repr_html_(), risk_score, high, medium, safe_count

# ------------------------------------------------
# MAIN UI CONTROLLER
# ------------------------------------------------

def show_safe_route():
    st.markdown('<div class="glass">', unsafe_allow_html=True)
    st.markdown("## 🚦 AI Safe Route Recommendation")
    st.caption("Optimized routing using pre-calculated safety metrics.")

    col_a, col_b = st.columns(2)
    with col_a:
        start = st.text_input("Start Location (e.g. Times Square)", key="start_loc")
    with col_b:
        dest = st.text_input("Destination (e.g. Central Park)", key="dest_loc")
    
    show_heatmap = st.checkbox("Show historical accident heatmap", value=True)

    if st.button("🚀 Find Optimal Routes"):
        if not start or not dest:
            st.warning("Please enter both start and destination.")
            return

        with st.spinner("Analyzing City-Wide Traffic Safety..."):
            sc = get_coordinates(start)
            dc = get_coordinates(dest)

            if not sc or not dc:
                st.error("Could not find coordinates for those locations. Try being more specific.")
                return

            G, r_safe, r_bal, r_fast = generate_routes(sc, dc)
            bs = load_blackspots()

            st.session_state.routes = {"Safe": r_safe, "Balanced": r_bal, "Fast": r_fast}
            st.session_state.G = G
            st.session_state.bs = bs
            st.session_state.sc = sc
            st.session_state.dc = dc
            st.session_state.route_generated = True

    # Display Results
    if st.session_state.route_generated:
        G = st.session_state.G
        bs = st.session_state.bs
        sc = st.session_state.sc
        dc = st.session_state.dc

        selected = st.radio("Choose Route Type:", ["Safe", "Balanced", "Fast"], horizontal=True)
        route = st.session_state.routes[selected]

        m_html, score, high, med, safe = plot_route(G, route, sc, dc, bs, show_heatmap)

        dist = calculate_distance(G, route)
        time = estimate_time(dist)
        dirs = generate_directions(G, route)

        # Overview Header
        st.markdown(f"### Results for {selected} Route")
        c1, c2, c3 = st.columns(3)
        c1.metric("📏 Distance", f"{dist:.2f} km")
        c2.metric("⏱ Estimated Time", f"{time:.1f} min")
        c3.metric("⚠ Risk Score", f"{score}/100", delta=-(100-score), delta_color="inverse")

        # Insights
        st.markdown("### 🟢 Safety Insights")
        st.info(f"Avoided **{high}** high-risk blackspots. **{safe}** segment(s) on this path are historically safe.")

        # Comparison Table
        comparison_data = []
        for r_name in ["Safe", "Balanced", "Fast"]:
            r = st.session_state.routes[r_name]
            d = calculate_distance(G, r)
            t = estimate_time(d)
            comparison_data.append({"Route": r_name, "KM": round(d, 2), "Min": round(t, 1)})
        st.table(comparison_data)

        # Map display
        components.html(m_html, height=600, scrolling=False)

        # Directions
        with st.expander("🧭 Turn-by-Turn Directions"):
            for i, step in enumerate(dirs[:20]):
                st.write(f"**{i+1}.** {step}")
            if len(dirs) > 20:
                st.write(f"*... and {len(dirs)-20} more steps.*")

    st.markdown('</div>', unsafe_allow_html=True)