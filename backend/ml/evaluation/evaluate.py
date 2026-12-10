import logging

import numpy as np
import pandas as pd

from backend.ml.evaluation.metrics import compute_classification_metrics
from backend.ml.models.model_config import TASK_SPECS, TEST_CSV_PATH, TOKENIZER_PATH
from backend.ml.preprocessing.tokenizer import load_tokenizer, texts_to_padded_sequences
from backend.ml.training.train_utils import encode_labels

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def evaluate_all_models() -> None:
    """Evaluate all available trained .keras models against datasets/processed/test.csv."""
    from tensorflow.keras.models import load_model

    if not TEST_CSV_PATH.exists():
        raise FileNotFoundError(
            f"Test split not found at {TEST_CSV_PATH}. Run training first."
        )

    tokenizer = load_tokenizer(TOKENIZER_PATH)
    test_df = pd.read_csv(TEST_CSV_PATH)

    for task_name, spec in TASK_SPECS.items():
        if not spec.artifact_path.exists():
            logger.warning("Skipping %s evaluation (artifact not found: %s)", task_name, spec.artifact_path)
            continue

        sub = test_df.dropna(subset=[spec.column]).reset_index(drop=True)
        x_test = texts_to_padded_sequences(tokenizer, sub["clean_text"].astype(str).tolist())
        y_true = encode_labels(sub[spec.column], spec)

        model = load_model(spec.artifact_path)
        probs = model.predict(x_test, verbose=0)
        y_pred = np.argmax(probs, axis=1)

        results = compute_classification_metrics(y_true, y_pred, spec.labels)
        print(f"\n=== {task_name.upper()} EVALUATION ===")
        print(f"Accuracy:    {results['accuracy']:.4f}")
        print(f"Macro F1:    {results['macro_f1']:.4f}")
        print(f"Weighted F1: {results['weighted_f1']:.4f}")
        print(results["report"])


if __name__ == "__main__":
    evaluate_all_models()
