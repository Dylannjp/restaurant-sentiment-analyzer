# Used this to clean up the reviews and split them into sentences

import pandas as pd
import spacy
import re
import logging
import os
import emoji

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(BASE_DIR, "data", "restaurant_reviews")
REVIEW_DIR = os.path.join(BASE_DIR, "data", "restaurant_review_cleaned")
SENTENCES_DIR = os.path.join(BASE_DIR, "data", "restaurant_review_cleaned")

try:
    nlp = spacy.load("en_core_web_sm")
except OSError:
    print("Spacy model not found")
    exit()

def clean_text(text):
    if not isinstance(text, str):
        return "", ""
    text = emoji.demojize(text, delimiters=(" :", ": "))
    text_normal = re.sub(r'\s+', ' ', text).strip()
    text_lower = text_normal.lower()
    return text_normal, text_lower

def clean_review_data(input_path, restaurant_id):
    logger.info(f"Loading data from{input_path}")
    df = pd.read_parquet(input_path)
    logger.info(f"Loaded {len(df)} reviews")


    df.columns = [col.lower() for col in df.columns]
    logger.info("Cleaning review data")
    df[['text_normal', 'text_lower']] = df['text'].apply(
        lambda x: pd.Series(clean_text(x))
    )

    df = df[df['text_lower'].str.len() >= 30].copy() # reviews must be longer than 30 characters

    output_path = f"{REVIEW_DIR}/cleaned_review_{restaurant_id}.parquet"
    df.to_parquet(output_path, index=False)
    logger.info(f"Done cleaning data")

    return df

def create_sentence_chunks(text, word_threshold=7):
    doc = nlp(text)
    chunks = []
    current_chunk = []

    for sent in doc.sents:
        sent_text = sent.text.strip()
        if not re.search(r'[a-zA-Z0-9]', sent_text):
            continue

        is_short = len(sent_text.split()) <= word_threshold

        if is_short:
            current_chunk.append(sent_text)
        else:
            if current_chunk:
                chunks.append(" ".join(current_chunk))
            chunks.append(sent_text)
            current_chunk = []

    if current_chunk:
        chunks.append(" ".join(current_chunk))

    return chunks

def create_sentences(cleaned_df, restaurant_id):
    logger.info("Splitting text into sentences")
    sentences_data = []
    cleaned_df['review_id'] = range(len(cleaned_df))

    for _, row in cleaned_df.iterrows():
        review_sentences = create_sentence_chunks(row['text_normal'])

        for sentences_id, sentences_text in enumerate(review_sentences):
            sentences_data.append({
                'review_id': row['review_id'],
                'sentence_id': f"{row['review_id']}_{sentences_id}",
                'sentence_text': sentences_text,
            })
    sentences_df = pd.DataFrame(sentences_data)

    output_path = f"{SENTENCES_DIR}/review_sentences_{restaurant_id}.parquet"
    sentences_df.to_parquet(output_path, index=False)
    logger.info(f"Cased sentence dataset with {len(sentences_df)} sentences saved to {output_path}")
    return sentences_df


if __name__ == "__main__":    

    businesses = []
    for filename in os.listdir(INPUT_DIR):

        match = re.search(r"reviews_(.+?)\.parquet", filename)
        if not match:
            logger.warning(f"Could not extract restaurant_id from '{filename}'. Skipping.")
            continue
        restaurant_id = match.group(1)

        cur_file = os.path.join(REVIEW_DIR, f"cleaned_review_{restaurant_id}.parquet")
        if os.path.exists(cur_file):
            continue # skip existing files 

        cleaned_reviews_df = clean_review_data(f"{INPUT_DIR}/{filename}", restaurant_id)
        sentence_dataset_df = create_sentences(cleaned_reviews_df, restaurant_id)
    