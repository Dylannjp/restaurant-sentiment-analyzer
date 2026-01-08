# Used this to train an NLP model using the sentence data I annotated

import pandas as pd
import numpy as np
import logging
import os
import torch
from torch.utils.data import DataLoader, Dataset
from torch import nn
import torch.nn.functional as F
from transformers import AutoTokenizer, AutoModel, get_linear_schedule_with_warmup
from sklearn.model_selection import train_test_split
from sklearn.metrics import f1_score, mean_absolute_error, roc_auc_score

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ANNOTATED_FILE = os.path.join(BASE_DIR, "data", "annotated_reviews.csv")
MODEL_SAVE_PATH = os.path.join(BASE_DIR, "models", "aspect_sentiment_model.pt")

ASPECTS = ["food", "service", "ambience", "value"]

os.makedirs(os.path.join(BASE_DIR, "models"), exist_ok=True)

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
MAX_LEN = 128
BATCH_SIZE = 32
EPOCHS = 20
LEARNING_RATE = 2e-5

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

class FocalLoss(nn.Module):
    def __init__(self, alpha=1, gamma=2, reduction='mean'):
        super(FocalLoss, self).__init__()
        self.alpha = alpha
        self.gamma = gamma
        self.reduction = reduction
        
    def forward(self, inputs, targets):
        BCE_loss = F.binary_cross_entropy_with_logits(inputs, targets, reduction='none')
        pt = torch.exp(-BCE_loss)
        F_loss = self.alpha * (1-pt)**self.gamma * BCE_loss

        if self.reduction == 'mean':
            return torch.mean(F_loss)
        elif self.reduction == 'sum':
            return torch.sum(F_loss)
        else:
            return F_loss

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

def train_and_evaluate():

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    logger.info(f"Using device: {device}")

    logger.info(f"Loading annotated data")
    df = pd.read_csv(ANNOTATED_FILE)
    df.dropna(subset=['sentence_text'], inplace=True)
    for aspect in ASPECTS:
        df[aspect] = df[aspect].fillna(0).astype(int)
        df[f"{aspect}_score"] = df[f"{aspect}_score"].fillna(0.0).astype(float)

    texts = df.sentence_text.to_numpy()
    aspect_labels = df[ASPECTS].to_numpy()
    sentiment_labels = df[[f"{aspect}_score" for aspect in ASPECTS]].to_numpy()

    X_train, X_val, y_aspect_train, y_aspect_val, y_score_train, y_score_val = train_test_split(
        texts, aspect_labels, sentiment_labels, test_size=0.2, random_state=42
    )
    tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

    train_dataset = ReviewDataset(X_train, y_aspect_train, y_score_train, tokenizer, MAX_LEN)
    val_dataset = ReviewDataset(X_val, y_aspect_val, y_score_val, tokenizer, MAX_LEN)
    train_loader = DataLoader(train_dataset, batch_size=BATCH_SIZE, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=BATCH_SIZE)

    model = AspectSentimentFineTuner(len(ASPECTS))
    model = model.to(device)

    optimizer = torch.optim.AdamW(model.parameters(), lr=2e-5)

    total_steps = len(train_loader) * EPOCHS
    scheduler = get_linear_schedule_with_warmup(
        optimizer,
        num_warmup_steps=int(total_steps*0.1),
        num_training_steps = total_steps
    )
    
    aspect_loss_fn = FocalLoss(alpha=1, gamma=2)
    sentiment_loss_fn = nn.MSELoss(reduction='none') 

    logger.info("Starting model training")
    for epoch in range(EPOCHS):
        model.train()
        losses = []
        
        for d in train_loader:
            input_ids = d["input_ids"].to(device)
            attention_mask = d["attention_mask"].to(device)
            targets_asp = d["aspect_labels"].to(device)
            targets_sent = d["sentiment_labels"].to(device)

            outputs_asp, outputs_sent = model(input_ids=input_ids, attention_mask=attention_mask)

            loss_asp = aspect_loss_fn(outputs_asp, targets_asp)

            loss_sent_raw = sentiment_loss_fn(outputs_sent, targets_sent)
            loss_sent_masked = loss_sent_raw * targets_asp
            loss_sent = loss_sent_masked.sum() / (targets_asp.sum() + 1e-8)

            loss = loss_asp + loss_sent
            losses.append(loss.item())

            loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), max_norm=1.0)
            optimizer.step()
            scheduler.step()
            optimizer.zero_grad()

        model.eval()
        all_aspect_preds, all_aspect_true = [], []
        all_sent_preds, all_sent_true, all_sent_masks = [], [], []

        with torch.no_grad():
            for d in val_loader:
                input_ids = d["input_ids"].to(device)
                attention_mask = d["attention_mask"].to(device)
                targets_asp = d["aspect_labels"].numpy()
                targets_sent = d["sentiment_labels"].numpy()

                outputs_asp, outputs_sent = model(input_ids=input_ids, attention_mask=attention_mask)

                preds = torch.sigmoid(outputs_asp).cpu().numpy()
                all_aspect_preds.extend(preds)
                all_aspect_true.extend(targets_asp)
                
                all_sent_preds.extend(outputs_sent.cpu().numpy())
                all_sent_true.extend(targets_sent)
                all_sent_masks.extend(targets_asp)

        all_aspect_true = np.array(all_aspect_true)
        all_aspect_preds = np.array(all_aspect_preds)
        binary_preds = (all_aspect_preds > 0.5).astype(int)

        logger.info(f"Epoch {epoch + 1}/{EPOCHS}")
        logger.info(f"Train Loss: {np.mean(losses):.4f}")

        for i, aspect in enumerate(ASPECTS):
            f1 = f1_score(all_aspect_true[:, i], binary_preds[:, i])
            logger.info(f"Aspect '{aspect}' F1: {f1:.4f}")

        sent_preds_flat = np.array(all_sent_preds).flatten()
        sent_true_flat = np.array(all_sent_true).flatten()
        sent_mask_flat = np.array(all_sent_masks).flatten().astype(bool)

        if sent_mask_flat.sum() > 0:
            mae = mean_absolute_error(sent_true_flat[sent_mask_flat], sent_preds_flat[sent_mask_flat])
            logger.info(f"Sentiment MAE: {mae:.4f}")

    logger.info(f"Training complete. Saving model to {MODEL_SAVE_PATH}")
    torch.save(model.state_dict(), MODEL_SAVE_PATH)


if __name__ == "__main__":
    train_and_evaluate()