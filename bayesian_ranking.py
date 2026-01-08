import pandas as pd
import numpy as np
import os
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_FILE = os.path.join(BASE_DIR, "data", "restaurant_final_score.csv")
OUTPUT_FILE = os.path.join(BASE_DIR, "data", "ranked_restaurants.csv")

ASPECTS = ["food", "service", "ambience", "value"]

def calculate_weighted_score(df, aspect, m_quantile=0.25):
    # Formula: Weighted score = (v / (v + m)) * R + (m / (v + m)) * C
    # https://arpitbhayani.me/blogs/bayesian-average/

    count_col = f"{aspect}_count"
    score_col = f"{aspect}_score"
    
    # C = The global average sentiment for this aspect across all restaurants
    C = df[score_col].mean()
    
    # m is the confidence threshold, and its set at the 25th percentile. if there's less than that mentions of an aspect, the score would be pulled towards the global score.
    m = df[count_col].quantile(m_quantile)
    
    # edge case for sparse data
    if m < 5:
        m = 5

    logger.info(f"Statistics for {aspect}")
    logger.info(f"Global Average (C): {C:.4f}")
    logger.info(f"Threshold (m): {m:.1f} mentions")

    def weighted_formula(row):
        v = row[count_col]
        R = row[score_col]
        
        # If no data, return the global average (neutral assumption)
        if v == 0 or pd.isna(R):
            return C
            
        return (v / (v + m) * R) + (m / (v + m) * C)

    return df.apply(weighted_formula, axis=1)

def main():
    if not os.path.exists(INPUT_FILE):
        logger.error(f"Input file not found: {INPUT_FILE}")
        return

    df = pd.read_csv(INPUT_FILE)
    logger.info(f"Loaded {len(df)} restaurants.")

    # Loop through every aspect and create a new "weighted" column
    for aspect in ASPECTS:
        df[f"{aspect}_weighted"] = calculate_weighted_score(df, aspect)

    # Overall score based on an arbitrary value for each aspect. modifiable later.
    df['overall_score'] = (
        (df['food_weighted'] * 0.4) +
        (df['service_weighted'] * 0.2) +
        (df['value_weighted'] * 0.2) +
        (df['ambience_weighted'] * 0.1)
    )

    df.to_csv(OUTPUT_FILE, index=False)
    logger.info(f"Saved ranked dataset to {OUTPUT_FILE}")

    # Demo
    print("\n--- COMPARISON: Top 5 Food Scores (Before vs After) ---")
    
    print("Raw score sorting")
    print(df.sort_values(by='food_score', ascending=False)[['restaurant_id', 'food_count', 'food_score', 'food_weighted']].head(5))

    print("Bayesian score sorting")
    print(df.sort_values(by='food_weighted', ascending=False)[['restaurant_id', 'food_count', 'food_score', 'food_weighted']].head(5))

if __name__ == "__main__":
    main()