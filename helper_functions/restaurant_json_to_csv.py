# Used this to combine all the seperate restaurant json data to one csv.

import json
import os
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(BASE_DIR, "data", "json_restaurant_data")
OUTPUT_DIR = os.path.join(BASE_DIR, "data", "combined_restaurants.csv")
records = []

def load_data_from_json(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

for filename in os.listdir(INPUT_DIR):
    try:
        data = load_data_from_json(f"{INPUT_DIR}/{filename}")
    except json.JSONDecodeError:
        print(f"Could not decode JSON from '{filename}'. Skipping file")
        continue

    record = {
        "id": data.get("id"),
        "name": data.get("displayName", {}).get("text"),
        "rating": data.get("rating"),
        "userRatingCount": data.get("userRatingCount"),
        "formattedAddress": data.get("formattedAddress"),
        "latitude": data.get("location", {}).get("latitude"),
        "longitude": data.get("location", {}).get("longitude"),
        "phone": data.get("nationalPhoneNumber"),
        "businessStatus": data.get("businessStatus"),
        "primaryType": data.get("primaryType"),
        "takeout": data.get("takeout"),
        "delivery": data.get("delivery"),
        "dineIn": data.get("dineIn"),
        "curbsidePickup": data.get("curbsidePickup"),
        "reservable": data.get("reservable"),
        "servesLunch": data.get("servesLunch"),
        "servesDinner": data.get("servesDinner"),
        "servesBeer": data.get("servesBeer"),
        "servesWine": data.get("servesWine"),
        "liveMusic": data.get("liveMusic"),
        "servesCocktails": data.get("servesCocktails"),
        "goodForChildren": data.get("goodForChildren"),
        "acceptsCreditCards": data.get("paymentOptions", {}).get("acceptsCreditCards"),
        "acceptsDebitCards": data.get("paymentOptions", {}).get("acceptsDebitCards"),
        "acceptsCashOnly": data.get("paymentOptions", {}).get("acceptsCashOnly"),
        "acceptsNfc": data.get("paymentOptions", {}).get("acceptsNfc"),
        "freeParkingLot": data.get("parkingOptions", {}).get("freeParkingLot"),
        "freeStreetParking": data.get("parkingOptions", {}).get("freeStreetParking"),
        "wheelchairAccessibleEntrance": data.get("accessibilityOptions", {}).get("wheelchairAccessibleEntrance"),
        "wheelchairAccessibleRestroom": data.get("accessibilityOptions", {}).get("wheelchairAccessibleRestroom"),
        "wheelchairAccessibleSeating": data.get("accessibilityOptions", {}).get("wheelchairAccessibleSeating"),
        "priceStartUSD": data.get("priceRange", {}).get("startPrice", {}).get("units"),
        "priceEndUSD": data.get("priceRange", {}).get("endPrice", {}).get("units"),
        "googleMapsUri": data.get("googleMapsUri"),
    }
    records.append(record)

df = pd.DataFrame(records)
df.to_csv(output_csv, index=False, encoding="utf-8")

print(f"Combined {len(df)} records into '{output_csv}'")