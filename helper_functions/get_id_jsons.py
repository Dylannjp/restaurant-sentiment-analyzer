# Used this to get id_jsons from the google places API, afterwards I used these IDs in the API again to get the restaurant info.

import random
import requests
import json
import os
import numpy as np
import time

def create_grid_points():
    sw_corner = (41.64, -87.94)
    ne_corner = (42.02, -87.52)
    lat_step = 0.00315
    lon_step = 0.00422

    # arrays of latitude and longitude points
    lat_points = np.arange(sw_corner[0], ne_corner[0], lat_step)
    lon_points = np.arange(sw_corner[1], ne_corner[1], lon_step)

    # nested list comprehension to create the grid
    grid_points = [(lat, lon) for lat in lat_points for lon in lon_points]
    
    print(f"Generated {len(grid_points)} grid points for the search (using NumPy).")
    return grid_points

connection_string = "x" # your google places API key
def make_nearby_search_call(latitude, longitude, radius=350.0):

    url = "https://places.googleapis.com/v1/places:searchNearby"

    payload = {
        "includedTypes": ["restaurant"],
        "maxResultCount": 20,  # request the maximum allowed per page (20 for this API)
        "locationRestriction": {
            "circle": {
                "center": {
                    "latitude": latitude,
                    "longitude": longitude
                },
                "radius": radius
            }
        }
    }
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": connection_string,
        "X-Goog-FieldMask": "places.id" 
    }

    try:
        response = requests.post(url, json=payload, headers=headers)
        response.raise_for_status() 
        return response.json()

    except requests.exceptions.RequestException as e:
        print(f"An error occurred: {e}")
        return None

def get_data(output_dir="json_data"):
    if not os.path.exists(output_dir):
        print(f"Creating directory: {output_dir}")
        os.makedirs(output_dir)
    failed_log_path = os.path.join(output_dir, "_failed_requests.txt")

    chicago_points = create_grid_points()
    empty_responses = 0
    failed_requests = 0

    for i, point in enumerate(chicago_points):
        lat, long = point
        filename = f"{lat:.4f}_{long:.4f}.json".replace('.', '_')
        filepath = os.path.join(output_dir, filename)

        if os.path.exists(filepath):
            print(f"({i+1}/{len(chicago_points)}) Skipping {filename}, already exists.")
            continue

        print(f"({i+1}/{len(chicago_points)}) Fetching data for point ({lat:.4f}, {long:.4f})...")
        
        response_json = make_nearby_search_call(lat, long)

        if response_json is not None:
            places_found = response_json.get('places', [])
            
            if places_found:
                # save file if list is not empty
                with open(filepath, 'w') as f:
                    json.dump(response_json, f, indent=2)
                print(f"Found {len(places_found)} places. Saved to {filename}")
            else:
                empty_responses += 1
                print("Found 0 places. Not saving file.")
        else:
            failed_requests += 1
            print(f"Failed to fetch data. Logging to {failed_log_path}")
            with open(failed_log_path, 'a') as f:
                f.write(f"{lat},{long}\n")
        time.sleep(1)
        
    print(f"Total empty responses not saved: {empty_responses}")
    print(f"Total failed requests logged: {failed_requests}")

def test_points():
    sample_size = 25
    chicago_points = create_grid_points()
    grid_sample = random.sample(chicago_points, sample_size)

    results_log = []

    for i, point in enumerate(grid_sample):
        print(f"Testing grid point {i+1}/{sample_size}...")
        lat, long = point
        response_json = make_nearby_search_call(lat, long) 
        num_results = len(response_json.get('places', []))

        log_entry = {
            'point': point,
            'results_count_page1': num_results
        }
        results_log.append(log_entry)

    import pandas as pd
    df_log = pd.DataFrame(results_log)
    print(df_log)

if __name__ == '__main__':
    get_data()