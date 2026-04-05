import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta
from modules.data_loader import get_unified_data

def show_analytics():
    st.markdown('<div class="glass">', unsafe_allow_html=True)
    st.title("🏙️ City Safety Analytics")
    st.write("Real-time trends and safety benchmarks across NYC Boroughs.")
    st.markdown('</div>', unsafe_allow_html=True)

    # Load Data
    df = get_unified_data()
    df['DATE'] = pd.to_datetime(df['DATE'])

    # 📈 KEY METRICS
    st.markdown("### Global Performance Stats")
    col1, col2, col3, col4 = st.columns(4)
    
    total_accidents = len(df)
    
    # Simple trend logic (synthetic since dates are generated)
    last_30_count = len(df[df['DATE'] > (df['DATE'].max() - timedelta(days=30))])
    prev_30_count = len(df[(df['DATE'] <= (df['DATE'].max() - timedelta(days=30))) & (df['DATE'] > (df['DATE'].max() - timedelta(days=60)))])
    
    change = ((last_30_count - prev_30_count) / prev_30_count) * 100 if prev_30_count > 0 else 0

    with col1:
        st.metric("Total Incidents", f"{total_accidents:,}", "Year-to-Date")
    with col2:
        st.metric("30D Trend", f"{last_30_count}", f"{change:.1f}%", delta_color="inverse")
    with col3:
        top_borough = df['BOROUGH'].value_counts().idxmax()
        st.metric("High Risk Zone", top_borough)
    with col4:
        avg_daily = len(df) / (df['DATE'].max() - df['DATE'].min()).days
        st.metric("Avg Daily", f"{avg_daily:.1f}")

    # 📊 CHARTS
    st.write("---")
    c1, c2 = st.columns(2)

    with c1:
        st.subheader("Accidents by Borough")
        b_data = df['BOROUGH'].value_counts().reset_index()
        b_data.columns = ['Borough', 'Incidents']
        fig_borough = px.bar(b_data, 
                             x='Borough', y='Incidents', 
                             color='Borough',
                             color_discrete_sequence=px.colors.qualitative.Pastel,
                             template="plotly_dark")
        fig_borough.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig_borough, use_container_width=True)

    with c2:
        st.subheader("Violation Breakdown")
        violations = df[['speeding', 'signal_violation', 'wrong_lane', 'drink_drive']].sum().reset_index()
        violations.columns = ['Violation', 'Count']
        fig_pie = px.pie(violations, values='Count', names='Violation', hole=0.4, template="plotly_dark")
        fig_pie.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
        st.plotly_chart(fig_pie, use_container_width=True)

    # 🕒 HOURLY TREND
    st.write("---")
    st.subheader("Accidents by Time of Day")
    hourly_counts = df['HOUR_OF_DAY'].value_counts().sort_index().reset_index()
    hourly_counts.columns = ['Hour', 'Incidents']
    fig_line = px.area(hourly_counts, x='Hour', y='Incidents', markers=True, template="plotly_dark")
    fig_line.update_layout(paper_bgcolor='rgba(0,0,0,0)', plot_bgcolor='rgba(0,0,0,0)')
    st.plotly_chart(fig_line, use_container_width=True)

    # 🏗️ RECENT ALERTS (Glassy Table)
    st.write("---")
    st.subheader("Recent High-Risk Incidents")
    recent_df = df.sort_values(by='DATE', ascending=False).head(10)[['DATE', 'BOROUGH', 'text_features']]
    recent_df['DATE'] = recent_df['DATE'].dt.strftime('%Y-%m-%d')
    
    # Clean 'unspecified' clutter
    def clean_features(x):
        cleaned = str(x).replace('unspecified', '').strip().title()
        return cleaned if cleaned else "General Traffic Incident"
    
    recent_df['Details'] = recent_df['text_features'].apply(clean_features)
    st.dataframe(recent_df[['DATE', 'BOROUGH', 'Details']], use_container_width=True)
