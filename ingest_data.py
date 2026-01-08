# Used this to write the restaurant data (in jsons) to the database.

import psycopg2
import json
import os
import glob
import logging
import pandas as pd

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger(__name__)

connection_string = "your db connection"

BOOLEAN_ATTRIBUTES = [
    "takeout", 
    "delivery", 
    "dineIn", 
    "curbsidePickup", 
    "reservable", 
    "servesLunch", 
    "servesDinner", 
    "servesBeer", 
    "servesWine", 
    "servesCocktails", 
    "goodForChildren",
    "goodForGroups",
    "servesBrunch", 
    "servesVegetarianFood", 
    "outdoorSeating"
]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(BASE_DIR, "data", "json_restaurant_data")
RANKING_FILE = os.path.join(BASE_DIR, "data", "ranked_restaurants.csv")

def load_data_from_json(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        return json.load(f)

def ingest_data(conn, restaurant_data): # parses and inserts the restaurant data into the database
    with conn.cursor() as cur:
        summary = restaurant_data.get('generativeSummary', {}).get('overview', {}).get('text', None)
        cur.execute(
            """
            INSERT INTO Restaurants (restaurant_id, name, address, latitude, longitude, avg_rating, rating_count, price_level, website_uri, gmaps_uri, business_status, primary_type, phone_number, summary, raw_data)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (restaurant_id) DO NOTHING; -- If the restaurant already exists, do nothing
            """,
            (
                restaurant_data.get('id'),
                restaurant_data.get('displayName', {}).get('text'),
                restaurant_data.get('formattedAddress'),
                restaurant_data.get('location', {}).get('latitude'),
                restaurant_data.get('location', {}).get('longitude'),
                restaurant_data.get('rating'),
                restaurant_data.get('userRatingCount'),
                restaurant_data.get('priceLevel'),
                restaurant_data.get('websiteUri'),
                restaurant_data.get('googleMapsUri'),
                restaurant_data.get('businessStatus'),
                restaurant_data.get('primaryType'),
                restaurant_data.get('nationalPhoneNumber'),
                summary,
                json.dumps(restaurant_data) 
            )
        )
        # data for categories & restaurant categories table
        restaurant_id = restaurant_data.get('id')
        if restaurant_id and 'types' in restaurant_data:
            for category_name in restaurant_data['types']:
                # make sure the category exists in the Categories table
                cur.execute(
                    """
                    INSERT INTO Categories (category_name) VALUES (%s)
                    ON CONFLICT (category_name) DO NOTHING;
                    """,
                    (category_name,)
                )
                # get category_id for the current category_name
                cur.execute("SELECT category_id FROM Categories WHERE category_name = %s;", (category_name,))
                category_id_result = cur.fetchone()
                if category_id_result:
                    category_id = category_id_result[0]
                    
                    # insert the link into the linking table
                    cur.execute(
                        """
                        INSERT INTO Restaurant_Categories (restaurant_id, category_id) VALUES (%s, %s)
                        ON CONFLICT (restaurant_id, category_id) DO NOTHING;
                        """,
                        (restaurant_id, category_id)
                    )

        # data for attributes and restaurant attributes table
        for attribute_name in BOOLEAN_ATTRIBUTES:

            # check if the attribute exists and is "TRUE" in the JSON
            if restaurant_data.get(attribute_name) is True:

                # make sure the attribute name exists in the Attributes table
                cur.execute(
                    "INSERT INTO Attributes (attribute_name) VALUES (%s) ON CONFLICT (attribute_name) DO NOTHING;", 
                    (attribute_name,)
                )
                # get the attribute_id
                cur.execute("SELECT attribute_id FROM Attributes WHERE attribute_name = %s;", (attribute_name,))
                attribute_id = cur.fetchone()[0]
                
                # insert the link into the Restaurant_Attributes table
                cur.execute(
                    "INSERT INTO Restaurant_Attributes (restaurant_id, attribute_id) VALUES (%s, %s) ON CONFLICT DO NOTHING;",
                    (restaurant_id, attribute_id)
                )

def ingest_scores(conn):
    """Ingests the ranked CSV data into the Restaurant_Scores table."""
    logger.info("Starting Score Ingestion...")
    
    if not os.path.exists(RANKING_FILE):
        logger.error("Ranking CSV not found.")
        return
    df = pd.read_csv(RANKING_FILE)
    # Prepare list of tuples for fast insertion
    records = []
    for _, row in df.iterrows():
        records.append((
            row['restaurant_id'],
            row['food_weighted'], row['service_weighted'], row['ambience_weighted'], row['value_weighted'], 
            row['food_count'], row['service_count'], row['ambience_count'], row['value_count'],
            row['overall_score']
        ))

    query = """
        INSERT INTO Restaurant_Scores (
            restaurant_id, 
            food_score, service_score, ambience_score, value_score,
            food_count, service_count, ambience_count, value_count,
            overall_score
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (restaurant_id) DO UPDATE SET
            food_score = EXCLUDED.food_score,
            service_score = EXCLUDED.service_score,
            ambience_score = EXCLUDED.ambience_score,
            value_score = EXCLUDED.value_score,
            food_count = EXCLUDED.food_count,
            service_count = EXCLUDED.service_count,
            ambience_count = EXCLUDED.ambience_count,
            value_count = EXCLUDED.value_count,
            overall_score = EXCLUDED.overall_score;
    """

    with conn.cursor() as cur:
        # Using executemany for speed
        cur.executemany(query, records)
    
    conn.commit()
    logger.info(f"Successfully ingested scores for {len(records)} restaurants.")

def main():

    conn = None
    try:
        conn = psycopg2.connect(connection_string)
        files = glob.glob(os.path.join(INPUT_DIR, "Ch*"))
        for file in files:
            try:
                data_object = load_data_from_json(f"{file}")
            except json.JSONDecodeError:
                print(f"Could not decode JSON from '{file}'. Skipping file")
                continue
            print(f"Processing restaurant: {data_object.get('displayName', {}).get('text')}")
            ingest_data(conn, data_object)
        print("Committing transaction...")
        conn.commit()
        #ingest_scores(conn)
        print("Data ingestion complete")

    except (Exception, psycopg2.DatabaseError) as error:
        print("Error while connecting to or writing to PostgreSQL:", error)
        if conn:
            # rollback the transaction if anything went wrong
            conn.rollback()
    finally:
        if conn:
            conn.close()
            print("Database connection closed.")

if __name__ == '__main__':
    main()