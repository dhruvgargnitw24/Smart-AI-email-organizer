# GloVe + LSTM Email Classification Pipeline

## Required Inputs Before Training
1. **Labeled Dataset:** `backend/ml/datasets/raw/emails.csv`
   Required columns:
   - `subject` (string)
   - `body` (string)
   - `category` (`Academic`, `Meetings & Events`, `Career & Jobs`, `Finance & Bills`, `Personal`, `Announcements & Updates`, `Promotions & Marketing`)
   - `urgency` (`High`, `Medium`, `Low`)
   - `reply_required` (`Yes`, `No`)
2. **Pre-trained GloVe Embeddings:** `backend/ml/embeddings/glove.6B.100d.txt`
3. **ML Dependencies:**
   ```powershell
   backend\.venv\Scripts\python.exe -m pip install -r backend\ml\requirements.txt
   ```

## Training the Three Independent Models
Run from the project root:
```powershell
backend\.venv\Scripts\python.exe -m backend.ml.training.train_category
backend\.venv\Scripts\python.exe -m backend.ml.training.train_urgency
backend\.venv\Scripts\python.exe -m backend.ml.training.train_reply
```
Training generates:
- `backend/ml/datasets/processed/{train,validation,test}.csv`
- `backend/ml/artifacts/tokenizer.pkl`
- `backend/ml/artifacts/embedding_matrix.npy`
- `backend/ml/artifacts/{category_model,urgency_model,reply_model}.keras`

## Evaluation
```powershell
backend\.venv\Scripts\python.exe -m backend.ml.evaluation.evaluate
```
