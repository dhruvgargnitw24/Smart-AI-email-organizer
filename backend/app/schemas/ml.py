from typing import List, Optional

from pydantic import BaseModel


class ModelArtifactStatus(BaseModel):
    """Load status of a single independent Keras LSTM model."""

    task: str
    artifact_filename: str
    artifact_path: str
    loaded: bool
    expected_labels: List[str]
    error: Optional[str] = None


class MLStatusResponse(BaseModel):
    """Status of tokenizer.pkl and the three independent LSTM classifiers."""

    artifacts_dir: str
    tokenizer_loaded: bool
    tokenizer_error: Optional[str] = None
    models: List[ModelArtifactStatus]


class ClassifyEmailResponse(BaseModel):
    """Result of running the three independent LSTM classifiers on an email."""

    email_id: int
    category: Optional[str] = None
    category_confidence: Optional[float] = None
    urgency: Optional[str] = None
    urgency_confidence: Optional[float] = None
    reply_required: Optional[str] = None
    reply_confidence: Optional[float] = None
    models_loaded: int
