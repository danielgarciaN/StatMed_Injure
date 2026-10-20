import pandas as pd


def build_gold(silver: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Extension point. No thresholds, ML transforms, or unvalidated features."""
    return {table: frame.copy(deep=True) for table, frame in silver.items()}
