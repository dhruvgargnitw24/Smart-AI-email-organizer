from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple

ML_ROOT = Path(__file__).resolve().parent.parent

RAW_DATASET_PATH = ML_ROOT / "datasets" / "raw" / "emails.csv"
PROCESSED_DIR = ML_ROOT / "datasets" / "processed"
TRAIN_CSV_PATH = PROCESSED_DIR / "train.csv"
VAL_CSV_PATH = PROCESSED_DIR / "validation.csv"
TEST_CSV_PATH = PROCESSED_DIR / "test.csv"

GLOVE_PATH = ML_ROOT / "embeddings" / "glove.6B.100d.txt"

ARTIFACTS_DIR = ML_ROOT / "artifacts"
TOKENIZER_PATH = ARTIFACTS_DIR / "tokenizer.pkl"
EMBEDDING_MATRIX_PATH = ARTIFACTS_DIR / "embedding_matrix.npy"

# Sequence & Embedding Hyperparameters
MAX_VOCAB_SIZE = 20000
MAX_SEQUENCE_LENGTH = 200
EMBEDDING_DIM = 100

# LSTM Architecture & Training Hyperparameters
LSTM_UNITS = 64
DROPOUT_RATE = 0.3
LEARNING_RATE = 1e-3
BATCH_SIZE = 32
EPOCHS = 15
RANDOM_SEED = 42


@dataclass(frozen=True)
class TaskSpec:
    """Configuration for an independent email classification task."""

    name: str
    column: str
    labels: Tuple[str, ...]
    artifact_filename: str

    @property
    def artifact_path(self) -> Path:
        return ARTIFACTS_DIR / self.artifact_filename


TASK_SPECS: Dict[str, TaskSpec] = {
    "category": TaskSpec(
        name="category",
        column="category",
        labels=(
            "Academic",
            "Meetings & Events",
            "Career & Jobs",
            "Finance & Bills",
            "Personal",
            "Announcements & Updates",
            "Promotions & Marketing",
        ),
        artifact_filename="category_model.keras",
    ),
    "urgency": TaskSpec(
        name="urgency",
        column="urgency",
        labels=("High", "Medium", "Low"),
        artifact_filename="urgency_model.keras",
    ),
    "reply": TaskSpec(
        name="reply",
        column="reply_required",
        labels=("Yes", "No"),
        artifact_filename="reply_model.keras",
    ),
}
