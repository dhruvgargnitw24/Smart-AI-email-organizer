from typing import Any, Optional

import numpy as np

from backend.ml.models.model_config import (
    DROPOUT_RATE,
    EMBEDDING_DIM,
    LEARNING_RATE,
    LSTM_UNITS,
    MAX_SEQUENCE_LENGTH,
)


def build_lstm_model(
    vocab_size: int,
    num_classes: int,
    embedding_matrix: Optional[np.ndarray] = None,
    embedding_dim: int = EMBEDDING_DIM,
    max_seq_len: int = MAX_SEQUENCE_LENGTH,
    lstm_units: int = LSTM_UNITS,
    dropout_rate: float = DROPOUT_RATE,
    learning_rate: float = LEARNING_RATE,
) -> Any:
    """Construct and compile a Keras Bidirectional LSTM classifier using GloVe embeddings."""
    from tensorflow.keras import Model
    from tensorflow.keras.layers import (
        Bidirectional,
        Dense,
        Dropout,
        Embedding,
        Input,
        LSTM,
        SpatialDropout1D,
    )
    from tensorflow.keras.optimizers import Adam

    inputs = Input(shape=(max_seq_len,), name="token_ids")

    if embedding_matrix is not None:
        embedding_layer = Embedding(
            input_dim=embedding_matrix.shape[0],
            output_dim=embedding_matrix.shape[1],
            weights=[embedding_matrix],
            trainable=False,
            mask_zero=True,
            name="glove_embedding",
        )(inputs)
    else:
        embedding_layer = Embedding(
            input_dim=vocab_size,
            output_dim=embedding_dim,
            trainable=True,
            mask_zero=True,
            name="trainable_embedding",
        )(inputs)

    x = SpatialDropout1D(dropout_rate)(embedding_layer)
    x = Bidirectional(LSTM(lstm_units, dropout=dropout_rate))(x)
    x = Dense(64, activation="relu")(x)
    x = Dropout(dropout_rate)(x)
    outputs = Dense(num_classes, activation="softmax", name="predictions")(x)

    model = Model(inputs=inputs, outputs=outputs)
    model.compile(
        optimizer=Adam(learning_rate=learning_rate),
        loss="sparse_categorical_crossentropy",
        metrics=["accuracy"],
    )
    return model
