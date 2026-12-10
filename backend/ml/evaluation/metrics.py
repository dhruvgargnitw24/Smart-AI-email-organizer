from typing import Any, Dict, Sequence

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)


def compute_classification_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    labels: Sequence[str],
) -> Dict[str, Any]:
    """Compute accuracy, F1 scores, classification report, and confusion matrix."""
    label_indices = list(range(len(labels)))
    return {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "macro_f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "weighted_f1": float(f1_score(y_true, y_pred, average="weighted", zero_division=0)),
        "report": classification_report(
            y_true,
            y_pred,
            labels=label_indices,
            target_names=list(labels),
            zero_division=0,
        ),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=label_indices).tolist(),
    }
