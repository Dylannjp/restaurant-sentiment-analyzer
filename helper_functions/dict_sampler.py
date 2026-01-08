# Used this to take a subset of dictionary jsons that I had.

import json
import random
import os

MASTER_ID_FILE = "unique_restaurant_ids.json"
SUBSET_ID_FILE = "place_ids_subset.json"
SUBSET_SIZE = 2500

def create_id_subset_json():

    if not os.path.exists(MASTER_ID_FILE):
        return
    
    with open(MASTER_ID_FILE, 'r', encoding='utf-8') as f:
        data = json.load(f)

    all_ids = list(data.keys())
    print(f"{len(all_ids)} unique IDs.")

    if len(all_ids) < SUBSET_SIZE:
        subset_ids = all_ids
    else:
        subset_ids = random.sample(all_ids, SUBSET_SIZE)
    subset_dict = {place_id: True for place_id in subset_ids}

    with open(SUBSET_ID_FILE, 'w', encoding='utf-8') as f:
        json.dump(subset_dict, f, indent=2)

    print("Script Cpmlete")

if __name__ == '__main__':
    create_id_subset_json()