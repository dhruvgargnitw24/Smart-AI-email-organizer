import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from backend.ml.models.model_config import (
    ARTIFACTS_DIR,
    MAX_SEQUENCE_LENGTH,
    TASK_SPECS,
    TOKENIZER_PATH,
    TaskSpec,
)
from backend.ml.preprocessing.clean_text import combine_subject_and_body
from backend.ml.preprocessing.tokenizer import load_tokenizer, texts_to_padded_sequences

logger = logging.getLogger(__name__)


@dataclass
class TaskPrediction:
    """Prediction label and softmax confidence from a single LSTM model."""

    label: Optional[str] = None
    confidence: Optional[float] = None


@dataclass
class EmailPredictionResult:
    """Combined predictions from the three independent LSTM models."""

    category: TaskPrediction
    urgency: TaskPrediction
    reply_required: TaskPrediction
    models_loaded: int


class _SingleLSTMTask:
    """Wrapper around one independent Keras LSTM model artifact."""

    def __init__(self, spec: TaskSpec, artifacts_dir: Path) -> None:
        self.spec = spec
        self.artifact_path = artifacts_dir / spec.artifact_filename
        self.model: Any = None
        self.load_error: Optional[str] = None

    @property
    def is_loaded(self) -> bool:
        return self.model is not None

    def load(self) -> None:
        self.model = None
        self.load_error = None
        if not self.artifact_path.exists():
            self.load_error = "Model artifact file not found."
            return
        try:
            from tensorflow.keras.models import load_model

            self.model = load_model(self.artifact_path)
            logger.info("Loaded %s LSTM model from %s", self.spec.name, self.artifact_path)
        except Exception as exc:
            self.load_error = f"Failed to load model: {exc.__class__.__name__}"
            logger.warning("Could not load %s model (%s): %s", self.spec.name, self.artifact_path, exc)

    def predict_sequence(self, padded_seq: np.ndarray) -> TaskPrediction:
        if self.model is None:
            return TaskPrediction()
        probs = self.model.predict(padded_seq, verbose=0)[0]
        best_idx = int(np.argmax(probs))
        confidence = round(float(probs[best_idx]), 4)
        label = self.spec.labels[best_idx]
        return TaskPrediction(label=label, confidence=confidence)


class LSTMInferenceService:
    """Loads tokenizer.pkl and the three independent .keras LSTM models for inference."""

    def __init__(self, artifacts_dir: Optional[str] = None) -> None:
        self.artifacts_dir = Path(artifacts_dir) if artifacts_dir else ARTIFACTS_DIR
        self.tokenizer: Any = None
        self.tokenizer_error: Optional[str] = None
        self.tasks: Dict[str, _SingleLSTMTask] = {}
        self.reload()

    def reload(self) -> None:
        """Load or reload tokenizer.pkl and all three .keras model artifacts."""
        self.tokenizer = None
        self.tokenizer_error = None
        tok_path = (
            self.artifacts_dir / TOKENIZER_PATH.name
            if self.artifacts_dir != ARTIFACTS_DIR
            else TOKENIZER_PATH
        )
        try:
            self.tokenizer = load_tokenizer(tok_path)
        except FileNotFoundError:
            self.tokenizer_error = f"Tokenizer not found at {tok_path}."
        except Exception as exc:
            self.tokenizer_error = f"Failed to load tokenizer: {exc.__class__.__name__}"

        self.tasks = {}
        for name, spec in TASK_SPECS.items():
            task_runner = _SingleLSTMTask(spec=spec, artifacts_dir=self.artifacts_dir)
            if self.tokenizer is not None:
                task_runner.load()
            else:
                task_runner.load_error = self.tokenizer_error
            self.tasks[name] = task_runner

    def predict(self, subject: str, body: str) -> EmailPredictionResult:
        """Run independent LSTM inference for category, urgency, and reply_required."""
        loaded_count = sum(1 for t in self.tasks.values() if t.is_loaded)
        if self.tokenizer is None or loaded_count == 0:
            return EmailPredictionResult(
                category=TaskPrediction(),
                urgency=TaskPrediction(),
                reply_required=TaskPrediction(),
                models_loaded=loaded_count,
            )

        cleaned = combine_subject_and_body(subject, body)
        padded = texts_to_padded_sequences(self.tokenizer, [cleaned], max_len=MAX_SEQUENCE_LENGTH)

        return EmailPredictionResult(
            category=self.tasks["category"].predict_sequence(padded),
            urgency=self.tasks["urgency"].predict_sequence(padded),
            reply_required=self.tasks["reply"].predict_sequence(padded),
            models_loaded=loaded_count,
        )

    def get_status(self) -> Dict[str, Any]:
        """Return load status for tokenizer and each independent LSTM classifier."""
        return {
            "artifacts_dir": str(self.artifacts_dir),
            "tokenizer_loaded": self.tokenizer is not None,
            "tokenizer_error": self.tokenizer_error,
            "models": [
                {
                    "task": name,
                    "artifact_filename": runner.spec.artifact_filename,
                    "artifact_path": str(runner.artifact_path),
                    "loaded": runner.is_loaded,
                    "expected_labels": list(runner.spec.labels),
                    "error": runner.load_error,
                }
                for name, runner in self.tasks.items()
            ],
        }


lstm_inference_service = LSTMInferenceService()
