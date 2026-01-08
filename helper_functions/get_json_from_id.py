# Used this to get the data using the google places API with the given restaurant IDs

import json
import os
import requests

FIELD_MASK = "id," \
"moved_place," \
"moved_place_id," \
"photos," \
"formattedAddress," \
"displayName," \
"location," \
"types," \
"primaryType," \
"businessStatus," \
"googleMapsUri," \
"websiteUri," \
"rating," \
"userRatingCount," \
"priceLevel," \
"priceRange," \
"nationalPhoneNumber," \
"accessibilityOptions," \
"regularOpeningHours," \
"editorialSummary," \
"reviewSummary," \
"takeout," \
"delivery," \
"dineIn," \
"neighborhoodSummary," \
"curbsidePickup," \
"reservable," \
"servesBrunch," \
"servesLunch," \
"servesDinner," \
"servesBeer," \
"servesWine," \
"servesCocktails," \
"servesVegetarianFood," \
"outdoorSeating," \
"liveMusic," \
"goodForChildren," \
"goodForGroups," \
"paymentOptions," \
"parkingOptions," \
"generativeSummary"

def load_data_from_json(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)
    
connection_string = "x" # your google places API key

def make_place_details_call(id):

    url = f"https://places.googleapis.com/v1/places/{id}"

    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": connection_string,
        "X-Goog-FieldMask": FIELD_MASK
    }

    try:
        response = requests.get(url, headers=headers)
        response.raise_for_status() 
        return response.json()

    except requests.exceptions.RequestException as e:
        print(f"An error occurred: {e}")
        return None
    
if __name__ == '__main__':

    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    INPUT_DIR = os.path.join(BASE_DIR, "data", "unique_restaurant_ids.json")
    OUTPUT_DIR = os.path.join(BASE_DIR, "data", "json_restaurant_data")

    failed_requests = 0
    if not os.path.exists(OUTPUT_DIR):
        print(f"Creating directory: {OUTPUT_DIR}")
        os.makedirs(OUTPUT_DIR)

    failed_log_path = os.path.join(OUTPUT_DIR, "_failed_requests.txt")
    id_json = load_data_from_json(INPUT_DIR)

    for dict_item in id_json.keys():
        response_json = make_place_details_call(dict_item)
        filename = f"{dict_item}"
        filepath = os.path.join(output_dir, filename)

        if response_json is not None:
            with open(filepath, 'w') as f:
                json.dump(response_json, f, indent=2)
            print(f"Found the restaurant details. Saved to {filename}")
        else:
            failed_requests += 1
            print(f"Failed to fetch data. Logging to {failed_log_path}")
            with open(failed_log_path, 'a') as f:
                # Write the coordinates, followed by a newline character
                f.write(f"{dict_item}\n")