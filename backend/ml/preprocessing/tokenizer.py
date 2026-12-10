import pickle
from pathlib import Path
from typing import Any, Sequence

import numpy as np

from backend.ml.models.model_config import (
    MAX_SEQUENCE_LENGTH,
    MAX_VOCAB_SIZE,
    TOKENIZER_PATH,
)


def fit_and_save_tokenizer(
    texts: Sequence[str],
    num_words: int = MAX_VOCAB_SIZE,
    save_path: Path = TOKENIZER_PATH,
) -> Any:
    """Fit a Keras Tokenizer on training texts and persist it to tokenizer.pkl."""
    from tensorflow.keras.preprocessing.text import Tokenizer

    tokenizer = Tokenizer(num_words=num_words, oov_token="<OOV>")
    tokenizer.fit_on_texts(texts)

    save_path.parent.mkdir(parents=True, exist_ok=True)
    with open(save_path, "wb") as f:
        pickle.dump(tokenizer, f)
    return tokenizer


def load_tokenizer(path: Path = TOKENIZER_PATH) -> Any:
    """Load a persisted Keras Tokenizer from disk."""
    if not path.exists():
        raise FileNotFoundError(f"Tokenizer artifact not found at {path}")
    with open(path, "rb") as f:
        return pickle.load(f)


def texts_to_padded_sequences(
    tokenizer: Any,
    texts: Sequence[str],
    max_len: int = MAX_SEQUENCE_LENGTH,
) -> np.ndarray:
    """Convert cleaned texts into padded integer sequences for LSTM input."""
    from tensorflow.keras.preprocessing.sequence import pad_sequences

    sequences = tokenizer.texts_to_sequences(texts)
    return pad_sequences(sequences, maxlen=max_len, padding="post", truncating="post")
