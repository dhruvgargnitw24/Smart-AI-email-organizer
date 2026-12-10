import logging

from backend.ml.training.train_utils import train_single_task

logging.basicConfig(level=logging.INFO)

if __name__ == "__main__":
    artifact_path = train_single_task("category")
    print(f"Trained category model saved to: {artifact_path}")
