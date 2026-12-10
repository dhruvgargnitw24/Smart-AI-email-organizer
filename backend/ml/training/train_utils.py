import logging
from pathlib import Path
from typing import Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight

from backend.ml.models.lstm_classifier import build_lstm_model
from backend.ml.models.model_config import (
    ARTIFACTS_DIR,
    BATCH_SIZE,
    EMBEDDING_MATRIX_PATH,
    EPOCHS,
    GLOVE_PATH,
    MAX_VOCAB_SIZE,
    PROCESSED_DIR,
    RANDOM_SEED,
    RAW_DATASET_PATH,
    TASK_SPECS,
    TEST_CSV_PATH,
    TOKENIZER_PATH,
    TRAIN_CSV_PATH,
    VAL_CSV_PATH,
    TaskSpec,
)
from backend.ml.preprocessing.clean_text import combine_subject_and_body
from backend.ml.preprocessing.embedding_matrix import (
    build_embedding_matrix,
    load_glove_embeddings,
)
from backend.ml.preprocessing.tokenizer import (
    fit_and_save_tokenizer,
    load_tokenizer,
    texts_to_padded_sequences,
)

logger = logging.getLogger(__name__)


def prepare_dataset_splits(
    raw_csv_path: Path = RAW_DATASET_PATH,
    processed_dir: Path = PROCESSED_DIR,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Load raw emails.csv, clean text, and create train/validation/test CSV splits."""
    if (
        TRAIN_CSV_PATH.exists()
        and VAL_CSV_PATH.exists()
        and TEST_CSV_PATH.exists()
    ):
        return (
            pd.read_csv(TRAIN_CSV_PATH),
            pd.read_csv(VAL_CSV_PATH),
            pd.read_csv(TEST_CSV_PATH),
        )

    if not raw_csv_path.exists():
        raise FileNotFoundError(
            f"Raw dataset not found at {raw_csv_path}. "
            "Place emails.csv with columns [subject, body, category, urgency, reply_required] "
            "in backend/ml/datasets/raw/."
        )

    df = pd.read_csv(raw_csv_path)
    required_cols = {"subject", "body", "category", "urgency", "reply_required"}
    missing = required_cols - set(df.columns)
    if missing:
        raise ValueError(f"emails.csv is missing required columns: {sorted(missing)}")

    df = df.copy()
    df["subject"] = df["subject"].fillna("").astype(str)
    df["body"] = df["body"].fillna("").astype(str)
    df["clean_text"] = [
        combine_subject_and_body(s, b) for s, b in zip(df["subject"], df["body"])
    ]
    df = df[df["clean_text"].str.len() > 0].reset_index(drop=True)

    stratify_col = df["category"] if df["category"].value_counts().min() >= 4 else None
    train_df, temp_df = train_test_split(
        df, test_size=0.30, random_state=RANDOM_SEED, stratify=stratify_col
    )
    stratify_temp = (
        temp_df["category"] if temp_df["category"].value_counts().min() >= 2 else None
    )
    val_df, test_df = train_test_split(
        temp_df, test_size=0.50, random_state=RANDOM_SEED, stratify=stratify_temp
    )

    processed_dir.mkdir(parents=True, exist_ok=True)
    train_df.to_csv(TRAIN_CSV_PATH, index=False)
    val_df.to_csv(VAL_CSV_PATH, index=False)
    test_df.to_csv(TEST_CSV_PATH, index=False)
    logger.info(
        "Saved dataset splits: train=%d, val=%d, test=%d",
        len(train_df),
        len(val_df),
        len(test_df),
    )
    return train_df, val_df, test_df


def prepare_shared_preprocessing(train_df: pd.DataFrame) -> Tuple[object, np.ndarray]:
    """Ensure tokenizer.pkl and GloVe embedding_matrix.npy exist and load them."""
    if TOKENIZER_PATH.exists():
        tokenizer = load_tokenizer(TOKENIZER_PATH)
    else:
        tokenizer = fit_and_save_tokenizer(
            train_df["clean_text"].astype(str).tolist(),
            num_words=MAX_VOCAB_SIZE,
            save_path=TOKENIZER_PATH,
        )

    if EMBEDDING_MATRIX_PATH.exists():
        embedding_matrix = np.load(EMBEDDING_MATRIX_PATH)
    else:
        glove_index = load_glove_embeddings(GLOVE_PATH)
        embedding_matrix = build_embedding_matrix(
            word_index=tokenizer.word_index,
            glove_index=glove_index,
            max_vocab_size=MAX_VOCAB_SIZE,
            save_path=EMBEDDING_MATRIX_PATH,
        )
    return tokenizer, embedding_matrix


def encode_labels(series: pd.Series, spec: TaskSpec) -> np.ndarray:
    """Map string class labels to integer indices defined in TaskSpec."""
    label_to_idx: Dict[str, int] = {label: i for i, label in enumerate(spec.labels)}
    unknown = set(series.dropna().astype(str).unique()) - set(label_to_idx.keys())
    if unknown:
        raise ValueError(
            f"Unexpected labels in column '{spec.column}' for task '{spec.name}': {sorted(unknown)}"
        )
    return series.astype(str).map(label_to_idx).to_numpy(dtype=np.int32)


def train_single_task(
    task_name: str,
    epochs: int = EPOCHS,
    batch_size: int = BATCH_SIZE,
) -> Path:
    """Train one independent GloVe + BiLSTM model and save its .keras artifact."""
    from tensorflow.keras.callbacks import EarlyStopping, ModelCheckpoint

    spec = TASK_SPECS[task_name]
    train_df, val_df, _ = prepare_dataset_splits()
    tokenizer, embedding_matrix = prepare_shared_preprocessing(train_df)

    train_sub = train_df.dropna(subset=[spec.column]).reset_index(drop=True)
    val_sub = val_df.dropna(subset=[spec.column]).reset_index(drop=True)

    x_train = texts_to_padded_sequences(tokenizer, train_sub["clean_text"].astype(str).tolist())
    x_val = texts_to_padded_sequences(tokenizer, val_sub["clean_text"].astype(str).tolist())
    y_train = encode_labels(train_sub[spec.column], spec)
    y_val = encode_labels(val_sub[spec.column], spec)

    present_classes = np.unique(y_train)
    weights = compute_class_weight("balanced", classes=present_classes, y=y_train)
    class_weight = {int(cls): float(w) for cls, w in zip(present_classes, weights)}

    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    model = build_lstm_model(
        vocab_size=embedding_matrix.shape[0],
        num_classes=len(spec.labels),
        embedding_matrix=embedding_matrix,
    )

    callbacks = [
        EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True),
        ModelCheckpoint(
            filepath=str(spec.artifact_path),
            monitor="val_loss",
            save_best_only=True,
        ),
    ]

    model.fit(
        x_train,
        y_train,
        validation_data=(x_val, y_val),
        epochs=epochs,
        batch_size=batch_size,
        class_weight=class_weight,
        callbacks=callbacks,
        verbose=1,
    )
    model.save(spec.artifact_path)
    logger.info("Saved %s model to %s", spec.name, spec.artifact_path)
    return spec.artifact_path
