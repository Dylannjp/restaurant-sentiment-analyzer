# Used this to infer the sentiments of the sentence data that i have.

import pandas as pd
import numpy as np
import logging
import os
import torch
from torch import nn
from transformers import AutoTokenizer, AutoModel
import glob

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INPUT_DIR = os.path.join(BASE_DIR, "data", "restaurant_review_sentences")
OUTPUT_DIR = os.path.join(BASE_DIR, "data", "restaurant_review_scored")
MODEL_PATH = os.path.join(BASE_DIR, "models", "aspect_sentiment_model.pt")

ASPECTS = ["food", "service", "ambience", "value"]
THRESHOLDS = {
    'food': 0.47, 
    'service': 0.44, 
    'ambience': 0.44, 
    'value': 0.41, 
    'wait_time': 0.42, 
    'general': 0.46
} # got this from optimize_threshold.py
MODEL_NAME = 'sentence-transformers/all-MiniLM-L6-v2'
BATCH_SIZE = 64

class AspectSentimentFineTuner(nn.Module):
    def __init__(self,n_aspects):
        super(AspectSentimentFineTuner, self).__init__()
        self.bert = AutoModel.from_pretrained(MODEL_NAME)
        self.drop = nn.Dropout(p=0.3)
        self.aspect_out = nn.Linear(self.bert.config.hidden_size, n_aspects)
        self.sentiment_out = nn.Linear(self.bert.config.hidden_size, n_aspects)

    def forward(self, input_ids, attention_mask):
        outputs = self.bert(input_ids=input_ids, attention_mask=attention_mask)
        token_embeddings = outputs.last_hidden_state
        input_mask_expanded = attention_mask.unsqueeze(-1).expand(token_embeddings.size()).float()
        sum_embeddings = torch.sum(token_embeddings * input_mask_expanded, 1)
        sum_mask = torch.clamp(input_mask_expanded.sum(1), min=1e-9)
        pooled_output = sum_embeddings/sum_mask

        output = self.drop(pooled_output)
        return self.aspect_out(output), self.sentiment_out(output)

def run_inference():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Running inference on: {device}")


    logger.info("Loading model")
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AspectSentimentFineTuner(len(ASPECTS))
    
    try:
        model.load_state_dict(torch.load(MODEL_PATH, map_location=device))
        model.to(device)
        model.eval()
        logger.info("Model weights loaded successfully.")
    except FileNotFoundError:
        logger.error(f"Model file not found at {MODEL_PATH}.")
        return

    files = glob.glob(os.path.join(INPUT_DIR, "review_sentences_*.parquet"))

    logger.info(f"Found {len(files)} files to process.")

    for i, filepath in enumerate(files):
        filename = os.path.basename(filepath)
        output_path = os.path.join(OUTPUT_DIR, f"scored_{filename}")
        
        if os.path.exists(output_path):
            continue 

        logger.info(f"Processing {i+1}/{len(files)}: {filename}")
        
        try:
            df = pd.read_parquet(filepath)
            if df.empty:
                continue
            texts = df["sentence_text"].tolist()

            all_probs = []
            all_sentiments = []

            for start_idx in range(0, len(texts), BATCH_SIZE):
                batch_texts = texts[start_idx : start_idx + BATCH_SIZE]
                
                # tokenzie input
                encoded = tokenizer.batch_encode_plus(
                    batch_texts,
                    padding=True,
                    truncation=True,
                    max_length=128,
                    return_tensors='pt'
                )
                
                input_ids = encoded['input_ids'].to(device)
                attention_mask = encoded['attention_mask'].to(device)

                # predict
                with torch.no_grad():
                    aspect_logits, sentiment_preds = model(input_ids, attention_mask)
                    
                    probs = torch.sigmoid(aspect_logits).cpu().numpy()
                    sents = sentiment_preds.cpu().numpy()
                    
                    all_probs.append(probs)
                    all_sentiments.append(sents)

            # concat batches
            final_probs = np.vstack(all_probs)
            final_sents = np.vstack(all_sentiments)

            for idx, aspect in enumerate(ASPECTS):
                # probability (0.0 to 1.0)
                df[f"prob_{aspect}"] = final_probs[:, idx]
                
                # binary prediction (1 if bigger threshold)
                df[f"is_{aspect}"] = (final_probs[:, idx] > THRESHOLDS[aspect]).astype(int)
                
                # sentiment score (-1.0 to 1.0)
                df[f"sent_{aspect}"] = final_sents[:, idx]

            # save file
            df.to_parquet(output_path, index=False)

        except Exception as e:
            logger.error(f"Failed to process {filename}: {e}")

    logger.info("Inference complete.")

if __name__ == "__main__":
    run_inference()