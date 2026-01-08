# Used this to filter out restaurants with less than 10 reviews

import json
import os
import glob

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(BASE_DIR, "data", "json_restaurant_data")
OUTPUT_DIR = os.path.join(BASE_DIR, "data", "json_restaurant_data_cleaned")

if not os.path.exists(OUTPUT_DIR):
    print(f"Creating directory: {OUTPUT_DIR}")
    os.makedirs(OUTPUT_DIR)

def load_data_from_json(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

if __name__ == "__main__":
    files = glob.glob(os.path.join(INPUT_DIR, "ChIJ*"))

    for i, input_path in enumerate(files):
        try:
            filename = os.path.basename(input_path)
            filepath = os.path.join(OUTPUT_DIR,filename)
            restaurant_data = load_data_from_json(input_path)
            review_count = restaurant_data.get('userRatingCount')
            if review_count is not None and review_count > 10 :
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(restaurant_data, f, indent=2)
        except Exception as e:
            print(f"Error processing {os.path.basename(input_path)}: {e}")

