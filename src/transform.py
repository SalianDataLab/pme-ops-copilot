# pyright: ignore
import pandas as pd


def clean_ventes(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce", dayfirst=True).dt.date
    df["produit"] = df["produit"].astype(str).str.strip()
    df["client"] = df["client"].astype(str).str.strip()
    df["montant"] = (
        df["montant"]
        .astype(str)
        .str.replace(",", ".")
        .str.replace(r"[^0-9.\-]", "", regex=True)
    )
    montant = pd.to_numeric(df["montant"], errors="coerce")
    df["montant"] = pd.Series(montant).fillna(0)
    df["id"] = pd.to_numeric(df["id"], errors="coerce")
    df = df.dropna(subset=["date", "produit", "client"])
    return df


def clean_stock(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["produit"] = df["produit"].astype(str).str.strip()
    quantite = pd.to_numeric(df["quantite"], errors="coerce")
    df["quantite"] = pd.Series(quantite).fillna(0).astype(int)
    seuil = pd.to_numeric(df["seuil_alerte"], errors="coerce")
    df["seuil_alerte"] = pd.Series(seuil).fillna(0).astype(int)
    return df


def clean_clients(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["id"] = df["id"].astype(str).str.strip()
    df["nom"] = df["nom"].astype(str).str.strip()
    df["segment"] = df["segment"].astype(str).str.strip()
    df["ville"] = df["ville"].astype(str).str.strip()
    delai = pd.to_numeric(df["delai_paiement"], errors="coerce")
    df["delai_paiement"] = pd.Series(delai).fillna(0).astype(int)
    df["statut"] = df["statut"].astype(str).str.strip()
    df = df.dropna(subset=["id", "nom"])
    return df


def clean_produits(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["id"] = df["id"].astype(str).str.strip()
    df["produit"] = df["produit"].astype(str).str.strip()
    df["categorie"] = df["categorie"].astype(str).str.strip()
    marge = pd.to_numeric(df["marge"], errors="coerce")
    df["marge"] = pd.Series(marge).fillna(0)
    prix_achat = pd.to_numeric(df["prix_achat"], errors="coerce")
    df["prix_achat"] = pd.Series(prix_achat).fillna(0)
    prix_vente = pd.to_numeric(df["prix_vente"], errors="coerce")
    df["prix_vente"] = pd.Series(prix_vente).fillna(0)
    df = df.dropna(subset=["id", "produit"])
    return df


def assign_missing_ids(cur, ventes: pd.DataFrame) -> pd.DataFrame:
    cur.execute("SELECT COALESCE(MAX(id), 0) FROM ventes")
    max_id = int(cur.fetchone()[0])
    ventes = ventes.copy()
    missing = ventes["id"].isna()
    if missing.any():
        start = max_id + 1
        count = int(missing.sum())  # type: ignore[reportGeneralTypeIssues]
        ventes.loc[missing, "id"] = range(start, start + count)
    ventes["id"] = ventes["id"].astype(int)
    return ventes


def prepare_ventes(
    ventes: pd.DataFrame, clients: pd.DataFrame, produits: pd.DataFrame
) -> tuple[pd.DataFrame, dict]:
    details = {"invalid_client": 0, "invalid_produit": 0}
    ventes = ventes.merge(
        clients[["id", "nom"]],
        left_on="client",
        right_on="nom",
        how="left",
        suffixes=("", "_client"),
    )
    if "id_client" in ventes.columns:
        ventes = ventes.rename(columns={"id_client": "client_id"})
    elif "id" in ventes.columns:
        ventes = ventes.rename(columns={"id": "client_id"})
    if "client_id" not in ventes.columns:
        ventes["client_id"] = None
    ventes = ventes.drop(columns=["nom"])

    ventes = ventes.merge(
        produits[["id", "produit"]],
        left_on="produit",
        right_on="produit",
        how="left",
        suffixes=("", "_prod"),
    )
    if "id_prod" in ventes.columns:
        ventes = ventes.rename(columns={"id_prod": "produit_id"})
    elif "id" in ventes.columns:
        ventes = ventes.rename(columns={"id": "produit_id"})
    if "produit_id" not in ventes.columns:
        ventes["produit_id"] = None

    details["invalid_client"] = int(ventes["client_id"].isna().sum())  # type: ignore[reportGeneralTypeIssues]
    details["invalid_produit"] = int(ventes["produit_id"].isna().sum())  # type: ignore[reportGeneralTypeIssues]
    ventes = ventes.dropna(subset=["client_id", "produit_id"])
    return ventes, details


def prepare_stock(
    stock: pd.DataFrame, produits: pd.DataFrame
) -> tuple[pd.DataFrame, dict]:
    details = {"invalid_produit": 0}
    stock = stock.merge(
        produits[["id", "produit"]],
        left_on="produit",
        right_on="produit",
        how="left",
        suffixes=("", "_prod"),
    )
    if "id_prod" in stock.columns:
        stock = stock.rename(columns={"id_prod": "produit_id"})
    elif "id" in stock.columns:
        stock = stock.rename(columns={"id": "produit_id"})
    if "produit_id" not in stock.columns:
        stock["produit_id"] = None
    details["invalid_produit"] = int(stock["produit_id"].isna().sum())  # type: ignore[reportGeneralTypeIssues]
    stock = stock.dropna(subset=["produit_id"])
    return stock, details


def hash_dataframe(df: pd.DataFrame, columns: list[str], row_hash) -> list[str]:
    return [row_hash(row) for row in df[columns].itertuples(index=False, name=None)]
