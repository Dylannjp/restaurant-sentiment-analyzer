# Filter restaurants that are not operational, sometimes they mess up the scraping.

import os
import json

def load_data_from_json(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

BASE_DIR = os.path.dirname(os.path.abspath(__filename__))
DATA_DIR = os.path.join(BASE_DIR, "data", "to_be_scraped")
scraped_ids = set()

print(f"Start: {len(os.listdir(DATA_DIR))} files")

for filename in os.listdir({DATA_DIR}):
    if filename:
        file = load_data_from_json(f'{DATA_DIR}/{filename}')
        businessStatus = file['businessStatus']
        if businessStatus != "OPERATIONAL":
            os.remove(f'{DATA_DIR}/{filename}')

print(f"End: {len(os.listdir({DATA_DIR}))} files")
