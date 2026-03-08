# pyright: ignore
import hashlib
import re
from pathlib import Path

import pandas as pd


def normalize_col(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(name).lower().strip())


def standardize_columns(
    df: pd.DataFrame, mapping: dict, required: list
) -> pd.DataFrame:
    rename = {}
    for col in df.columns:
        key = normalize_col(col)
        if key in mapping:
            rename[col] = mapping[key]
    df = df.rename(columns=rename)
    for col in required:
        if col not in df.columns:
            df[col] = None
    return df.loc[:, required].copy()


def read_file(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, dtype=str, keep_default_na=False)
    return pd.read_excel(path, dtype=str)


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def row_hash(values) -> str:
    if values is None:
        raw = ""
    else:
        raw = "|".join(["" if v is None else str(v) for v in values])
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
