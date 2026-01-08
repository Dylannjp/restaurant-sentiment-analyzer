# Used this to find the optimal thresholds for the sentiment inferrence

import pandas as pd
import numpy as np
import logging
import os
import torch
from torch.utils.data import DataLoader, Dataset
from sklearn.metrics import f1_score
from transformers import AutoTokenizer, AutoModel
from torch import nn

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(message)s')
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ANNOTATED_FILE = os.path.join(BASE_DIR, "data", "annotated_reviews.csv")
MODEL_PATH = os.path.join(BASE_DIR, "models", "aspect_sentiment_model.pt")
ASPECTS = ["food", "service", "ambience", "value"]
MODEL_NAME = 'sentence-transformers/all-MiniLM-L6-v2'
MAX_LEN = 128
BATCH_SIZE = 32

class ReviewDataset(Dataset):
    def __init__(self, texts, aspect_labels, sentiment_labels, tokenizer, max_len):
        self.texts = texts
        self.aspect_labels = aspect_labels
        self.sentiment_labels = sentiment_labels
        self.tokenizer = tokenizer
        self.max_len = max_len

    def __len__(self):
        return len(self.texts)

    def __getitem__(self, item):
        text = str(self.texts[item])
        encoding = self.tokenizer.encode_plus(
            text,
            add_special_tokens=True,
            max_length=self.max_len,
            return_token_type_ids=False,
            padding='max_length',
            truncation=True,
            return_attention_mask=True,
            return_tensors='pt',
        )

        return {
            'input_ids': encoding['input_ids'].flatten(),
            'attention_mask': encoding['attention_mask'].flatten(),
            'aspect_labels': torch.tensor(self.aspect_labels[item], dtype=torch.float),
            'sentiment_labels': torch.tensor(self.sentiment_labels[item], dtype=torch.float)
        }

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

def find_best_thresholds():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    
    # load data
    df = pd.read_csv(ANNOTATED_FILE)
    df.dropna(subset=['sentence_text'], inplace=True)
    for aspect in ASPECTS:
        df[aspect] = df[aspect].fillna(0).astype(int)
        df[f"{aspect}_score"] = df[f"{aspect}_score"].fillna(0.0).astype(float)

    # load model
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)
    model = AspectSentimentFineTuner(len(ASPECTS))
    model.load_state_dict(torch.load(MODEL_PATH, map_location=device))
    model.to(device)
    model.eval()

    # get predictions for annotated data
    dataset = ReviewDataset(df.sentence_text.values, df[ASPECTS].values, df[[f"{a}_score" for a in ASPECTS]].values, tokenizer, MAX_LEN)
    loader = DataLoader(dataset, batch_size=BATCH_SIZE, shuffle=False)

    all_probs = []
    all_true = []

    logger.info("Generating predictions...")
    with torch.no_grad():
        for d in loader:
            input_ids = d["input_ids"].to(device)
            attention_mask = d["attention_mask"].to(device)
            targets = d["aspect_labels"].numpy()

            outputs, _ = model(input_ids, attention_mask)
            probs = torch.sigmoid(outputs).cpu().numpy()
            
            all_probs.extend(probs)
            all_true.extend(targets)

    all_probs = np.array(all_probs)
    all_true = np.array(all_true)

    # find optimal threshold
    best_thresholds = {}
    
    logger.info("\n--- OPTIMAL THRESHOLDS ---")
    for i, aspect in enumerate(ASPECTS):
        best_f1 = 0
        best_thresh = 0.5
        
        # test thresholds from 0.30 to 0.95
        for thresh in np.arange(0.3, 0.96, 0.01):
            preds = (all_probs[:, i] > thresh).astype(int)
            f1 = f1_score(all_true[:, i], preds)
            
            if f1 > best_f1:
                best_f1 = f1
                best_thresh = thresh
        
        best_thresholds[aspect] = best_thresh
        logger.info(f"{aspect.upper()}: Threshold = {best_thresh:.2f} (F1: {best_f1:.4f})")
    
    print(best_thresholds)

if __name__ == "__main__":
    find_best_thresholds()