import logging
from pathlib import Path
from typing import Dict, Optional

import numpy as np

from backend.ml.models.model_config import (
    EMBEDDING_DIM,
    EMBEDDING_MATRIX_PATH,
    GLOVE_PATH,
    MAX_VOCAB_SIZE,
)

logger = logging.getLogger(__name__)


def load_glove_embeddings(
    glove_path: Path = GLOVE_PATH,
    embedding_dim: int = EMBEDDING_DIM,
) -> Dict[str, np.ndarray]:
    """Load pre-trained GloVe word vectors from disk."""
    if not glove_path.exists():
        raise FileNotFoundError(
            f"GloVe embeddings file not found at {glove_path}. "
            "Download glove.6B.100d.txt and place it in backend/ml/embeddings/."
        )

    embeddings_index: Dict[str, np.ndarray] = {}
    with open(glove_path, "r", encoding="utf-8") as f:
        for line in f:
            values = line.rstrip().split(" ")
            word = values[0]
            vector = np.asarray(values[1:], dtype="float32")
            if vector.shape[0] == embedding_dim:
                embeddings_index[word] = vector

    logger.info("Loaded %d GloVe vectors (%dd) from %s", len(embeddings_index), embedding_dim, glove_path)
    return embeddings_index


def build_embedding_matrix(
    word_index: Dict[str, int],
    glove_index: Dict[str, np.ndarray],
    max_vocab_size: int = MAX_VOCAB_SIZE,
    embedding_dim: int = EMBEDDING_DIM,
    save_path: Optional[Path] = EMBEDDING_MATRIX_PATH,
) -> np.ndarray:
    """Build an embedding matrix aligned with tokenizer.word_index and optionally save it."""
    vocab_size = min(max_vocab_size, len(word_index) + 1)
    matrix = np.zeros((vocab_size, embedding_dim), dtype="float32")

    hits = 0
    for word, idx in word_index.items():
        if idx >= vocab_size:
            continue
        vec = glove_index.get(word)
        if vec is not None:
            matrix[idx] = vec
            hits += 1

    logger.info("Built embedding matrix shape=%s (GloVe hits: %d/%d)", matrix.shape, hits, vocab_size)

    if save_path is not None:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        np.save(save_path, matrix)
    return matrix
