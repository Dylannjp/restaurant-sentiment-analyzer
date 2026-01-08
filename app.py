# All AI generated, just trying it out.

import streamlit as st
import pandas as pd
import psycopg2
import os
import pydeck as pdk
import numpy as np
from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
import logging


st.set_page_config(page_title="Restaurant Review Analyzer", layout="wide", page_icon="🍽️")
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
connection_string = "your db connection"

def apply_custom_styling():
    st.markdown("""
        <style>
            .stApp { font-family: 'Helvetica Neue', Helvetica, Arial, sans-serif; }
            .block-container { padding-top: 2rem; padding-bottom: 2rem; }
            div[data-testid="stMetric"] {
                background-color: #f8f9fa; border: 1px solid #e9ecef;
                padding: 15px; border-radius: 10px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.05); text-align: center;
            }
            h1 { color: #2C3E50; font-weight: 800; letter-spacing: -1px; }
            h3 { color: #34495E; font-weight: 600; margin-bottom: 0px; }
            a { text-decoration: none; color: #3498DB; font-weight: bold; }
            a:hover { text-decoration: underline; }
        </style>
    """, unsafe_allow_html=True)

@st.cache_data
def load_data():
    conn = psycopg2.connect(connection_string)
    # Updated query to grab rich metadata
    query = """
        SELECT 
            r.name, r.address, r.price_level, r.latitude, r.longitude,
            r.website_uri, r.avg_rating, r.rating_count, r.primary_type, r.business_status,
            s.* 
        FROM Restaurants r
        JOIN Restaurant_Scores s ON r.restaurant_id = s.restaurant_id
    """
    df = pd.read_sql_query(query, conn)
    conn.close()
    return df

def calculate_user_score(df, weights):
    total_weight = sum(weights.values())
    if total_weight == 0: return df
    
    df['user_score'] = 0.0
    for aspect, weight in weights.items():
        col_name = f"{aspect}_score"
        df['user_score'] += df[col_name].fillna(0) * (weight / total_weight)
        
    return df.sort_values(by="user_score", ascending=False)

def get_coordinates(address):
    """Geocodes address to lat/lon."""
    try:
        geolocator = Nominatim(user_agent="dining_insight_app")
        location = geolocator.geocode(f"{address}, Chicago, IL")
        if location:
            return location.latitude, location.longitude
    except:
        return None
    return None

def calculate_distance(df, user_lat, user_lon):
    """Vectorized Haversine Distance Calculation."""
    R = 6371.0 # Earth radius in km
    lat1 = np.radians(user_lat)
    lon1 = np.radians(user_lon)
    lat2 = np.radians(df['latitude'])
    lon2 = np.radians(df['longitude'])

    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = np.sin(dlat / 2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon / 2)**2
    c = 2 * np.arctan2(np.sqrt(a), np.sqrt(1 - a))
    return R * c

def _render_card_content(row, show_distance, use_inner_expander):
    """
    Internal helper to render the body of the card (Metrics, Links, Charts).
    """
    # Sub-header info
    dist_str = f" | 🚗 {row['distance_km']:.1f} km" if show_distance and 'distance_km' in row else ""
    price = row['price_level'] if row['price_level'] else "Price N/A"
    rtype = row['primary_type'] if row['primary_type'] else "Restaurant"
    st.caption(f"📍 {row['address']} | 💲 {price} | 🍴 {rtype}{dist_str}")
    
    # Metrics
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Food", f"{row['food_score']:.2f}")
    c2.metric("Service", f"{row['service_score']:.2f}")
    c3.metric("Ambiance", f"{row['ambience_score']:.2f}")
    c4.metric("Value", f"{row['value_score']:.2f}")

    # Details Section Logic
    # If we are already inside an expander (collapsed mode), we show details directly.
    # If we are in the main list, we hide details behind an inner expander.
    if use_inner_expander:
        container = st.expander("See Details & Links")
    else:
        container = st.container()
        st.markdown("---") # Add a visual separator for the flattened view

    with container:
        k1, k2, k3 = st.columns(3)
        k1.write(f"⭐ **Google:** {row['avg_rating']} ({row['rating_count']})")
        k2.write(f"📅 **Status:** {row['business_status']}")
        
        links = []
        if row['website_uri']: links.append(f"[🌐 Website]({row['website_uri']})")
        # if row['google_maps_uri']: links.append(f"[🗺️ Maps]({row['google_maps_uri']})")
        st.markdown(" | ".join(links))
        
        st.caption("Review Volume Analysis:")
        mentions_data = pd.DataFrame({
            'Aspect': ['Food', 'Service', 'Ambience', 'Value'],
            'Mentions': [row['food_count'], row['service_count'], row['ambience_count'], row['value_count']]
        })
        st.bar_chart(mentions_data, x='Aspect', y='Mentions', height=150)

def display_restaurant_card(row, show_distance=False, collapsed=False):
    """
    Renders a restaurant card. 
    If collapsed=True, hides everything behind an expander (perfect for the 'Far' list).
    """
    # MODE 1: Collapsed (Far List)
    if collapsed:
        # Create a clickable summary label
        dist_str = f" | 🚗 {row['distance_km']:.1f} km" if show_distance and 'distance_km' in row else ""
        label = f"**{row['name']}** | Match: {int(row['user_score']*100)}%{dist_str}"
        
        with st.expander(label):
            # Render content directly (no inner expander) to avoid UI clutter
            _render_card_content(row, show_distance, use_inner_expander=False)
            
    # MODE 2: Expanded (Main List)
    else:
        with st.container():
            # Standard Title Header
            c_title, c_score = st.columns([3, 1])
            with c_title:
                st.markdown(f"### {row['name']}")
            with c_score:
                match_color = "green" if row['user_score'] > 0.7 else "orange" if row['user_score'] > 0.5 else "red"
                st.markdown(f"<div style='text-align:right; color:{match_color}; font-weight:bold; font-size:1.2em;'>{int(row['user_score']*100)}% Match</div>", unsafe_allow_html=True)
            
            # Render content with an inner expander for details
            _render_card_content(row, show_distance, use_inner_expander=True)
            st.divider()
# --- Main App ---

def main():
    apply_custom_styling()
    st.title("Smart Restaurant Searcher 🍽️")
    st.markdown("Search restaurant by different aspects according to your needs. Based on user reviews in google maps.")

    df_master = load_data()
    if df_master is None: return

    # --- SIDEBAR: ALL FILTERS ---
    st.sidebar.header("1. Adjust Priorities")
    weights = {
        'food': st.sidebar.slider("Food Quality", 0, 100, 50),
        'service': st.sidebar.slider("Service", 0, 100, 30),
        'value': st.sidebar.slider("Value / Price", 0, 100, 30),
        'ambience': st.sidebar.slider("Ambience", 0, 100, 10)
    }

    st.sidebar.divider()
    st.sidebar.header("2. Filter Options")
    price_filter = st.sidebar.multiselect(
        "Price Level", 
        options=df_master['price_level'].unique(),
        default=df_master['price_level'].unique()
    )
    
    # Address Input moved to Sidebar for Global Effect
    user_address = st.sidebar.text_input("Your Location (Optional):", placeholder="e.g. 'Wrigley Field'")
    max_km = st.sidebar.slider("Max Distance (km)", 1, 20, 5)
    top_n = st.sidebar.slider("Max Results to Show", min_value=5, max_value=100, value=10, step=5)
    # --- CORE LOGIC ---
    # 1. Filter by Price
    df_filtered = df_master[df_master['price_level'].isin(price_filter)].copy()
    
    # 2. Calculate Scores
    df_ranked = calculate_user_score(df_filtered, weights)

    # 3. Handle Location Logic
    user_coords = None
    df_nearby = df_ranked # Default: Show everything
    df_far = pd.DataFrame() # Default: Empty

    if user_address:
        coords = get_coordinates(user_address)
        if coords:
            user_coords = coords
            st.sidebar.success("📍 Location Found")
            
            # Calculate Distance
            df_ranked['distance_km'] = calculate_distance(df_ranked, user_coords[0], user_coords[1])
            
            # Split Data: Nearby vs Far
            df_nearby = df_ranked[df_ranked['distance_km'] <= max_km].copy()
            df_far = df_ranked[df_ranked['distance_km'] > max_km].head(10).copy() # Top 10 "Worth the drive"
        else:
            st.sidebar.error("Address not found")

    display_data = df_nearby.head(top_n)
    # --- DISPLAY COLUMNS ---
    col1, col2 = st.columns([3, 2])

    # === COLUMN 1: MAIN LIST (Matches within Radius) ===
    with col1:
        display_data = df_nearby.head(top_n)
        
        if user_coords:
            st.subheader(f"Top Matches within {max_km}km")
        else:
            st.subheader("Top Matches (Citywide)")

        if display_data.empty:
            st.warning("No restaurants found matching criteria in this area.")

        for idx, row in display_data.iterrows():
            display_restaurant_card(row, show_distance=bool(user_coords))

    # === COLUMN 2: MAP & FAR LIST ===
    with col2:
        st.subheader("Map View")
        
        # Map Data: Use the Nearby list + User Location
        map_data = df_nearby.head(top_n).dropna(subset=['latitude', 'longitude']).copy()

        # Colors
        def get_color(score):
            norm_score = max(0, min(1, score))
            return [255 * (1 - norm_score), 255 * norm_score, 0, 200]

        map_data['fill_color'] = map_data['user_score'].apply(get_color)

        layers = []

        # Layer 1: Restaurants
        rest_layer = pdk.Layer(
            "ScatterplotLayer",
            data=map_data,
            get_position='[longitude, latitude]',
            get_fill_color='fill_color',
            get_radius=20,
            pickable=True,
            opacity=0.8,
            stroked=True,
            filled=True,
            line_width_min_pixels=1,
            get_line_color=[0, 0, 0],
            radius_min_pixels=6,
            radius_max_pixels=30,
        )
        layers.append(rest_layer)

        # Layer 2: User Location (Blue Dot)
        view_state = None
        if user_coords:
            user_df = pd.DataFrame([{'name': 'YOU', 'lat': user_coords[0], 'lon': user_coords[1]}])
            user_layer = pdk.Layer(
                "ScatterplotLayer",
                data=user_df,
                get_position='[lon, lat]',
                get_fill_color=[0, 100, 255, 200],
                get_line_color=[255, 255, 255],
                get_radius=20,
                radius_min_pixels=8,
                stroked=True,
                filled=True,
                pickable=True,
                line_width_min_pixels=2,
            )
            layers.append(user_layer)
            
            # Recenter Map on User
            view_state = pdk.ViewState(latitude=user_coords[0], longitude=user_coords[1], zoom=13, pitch=0)
        else:
            # Default Center (Chicago) if no address
            if not map_data.empty:
                center_lat = map_data.iloc[0]['latitude']
                center_lon = map_data.iloc[0]['longitude']
                view_state = pdk.ViewState(latitude=center_lat, longitude=center_lon, zoom=12, pitch=0)
            else:
                view_state = pdk.ViewState(latitude=41.8781, longitude=-87.6298, zoom=12, pitch=0)

        st.pydeck_chart(pdk.Deck(
            map_style=None,
            initial_view_state=view_state,
            layers=layers,
            tooltip={"html": "<b>{name}</b><br/>Match: {user_score}<br/>Price: {price_level}", "style": {"backgroundColor": "steelblue", "color": "white"}}
        ))

        # --- "Worth the Drive" List ---
        # Only show this if user entered a location AND there are filtered results
        if user_coords and not df_far.empty:
            st.divider()
            st.subheader("Worth the Drive")
            st.caption(f"High matches outside your {max_km}km radius")
            
            for _, row in df_far.iterrows():
                display_restaurant_card(row, show_distance=True, collapsed=True)

if __name__ == "__main__":
    main()