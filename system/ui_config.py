import streamlit as st
import base64
import os

def apply_global_style():

    def get_base64(file_path):
        # Calculate robust path relative to the script's location
        current_dir = os.path.dirname(os.path.abspath(__file__))
        root_dir = os.path.dirname(current_dir)
        full_path = os.path.join(root_dir, file_path)
        with open(full_path, "rb") as f:
            return base64.b64encode(f.read()).decode()

    bg_img = get_base64("assets/bg.png")

    st.markdown(f"""
    <style>

    html, body, [data-testid="stAppViewContainer"] {{
        height: 100%;
        margin: 0;
        padding: 0;
    }}

    header, footer {{
        display: none !important;
    }}

    /* 🔥 FULL BACKGROUND */
    [data-testid="stAppViewContainer"] {{
        background:
            linear-gradient(rgba(0,0,0,0.75), rgba(0,0,0,0.85)),
            url("data:image/png;base64,{bg_img}");
        background-size: cover;
        background-position: center;
        background-attachment: fixed;
    }}

    # /* 🔥 TEXT VISIBILITY FIX */
    # span, label {{
    #     color: #f9fafb !important;
    # }}

    /* 🔥 GLASS CARD */
    .glass {{
        background: rgba(255,255,255,0.08);
        backdrop-filter: blur(20px);
        -webkit-backdrop-filter: blur(20px);
        border-radius: 18px;
        padding: 25px;
        border: 1px solid rgba(255,255,255,0.2);
        box-shadow: 0 10px 40px rgba(0,0,0,0.7);
        color: white;
        margin-bottom: 20px;
    }}

    /* 🔥 INPUTS */
    input, textarea {{
        background: rgba(255,255,255,0.95) !important;
        border-radius: 10px !important;
        color: black !important;
    }}

    /* 🔥 BUTTON */
    .stButton > button {{
        background: linear-gradient(90deg,#ff4b2b,#ff416c) !important;
        color: white !important;
        border-radius: 10px;
        border: none;
        font-weight: 600;
    }}

    .stButton > button p {{
        color: white !important;
    }}

    .stButton > button:hover {{
        transform: scale(1.05);
        box-shadow: 0 5px 20px rgba(255,65,108,0.5);
    }}

    </style>
    """, unsafe_allow_html=True)