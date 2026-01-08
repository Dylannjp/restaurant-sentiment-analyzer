# Filter restaurants that have already been scraped

import os
import shutil

BASE_DIR = os.path.dirname(os.path.abspath(__filename__))
SRC_DIR = os.path.join(BASE_DIR, "data", "json_restaurant_data")
REVIEWS_DIR = os.path.join(BASE_DIR, "data", "restaurant_reviews")
DEST_DIR = os.path.join(BASE_DIR, "data", "to_be_scraped")

os.makedirs(DEST_DIR, exist_ok=True)

scraped_ids = set()
for filename in os.listdir(REVIEWS_DIR):
    id = filename[8:-8] # take only the ID out of the filename
    scraped_ids.add(id)

print(f"Found {len(scraped_ids)} review files")

files_copied = 0
for filename in os.listdir(SRC_DIR):
    if filename in scraped_ids:
        continue
    else:
        src_path = os.path.join(SRC_DIR, filename)
        dest_path = os.path.join(DEST_DIR, filename)

        try:
            shutil.copy2(src_path, dest_path)
            files_copied += 1
        except Exception as e:
            print(f"Error copying filename: {e}")

print(f"Finished - Copied: {files_copied} files")