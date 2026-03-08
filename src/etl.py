# pyright: ignore
# pyright: reportGeneralTypeIssues=false
import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # optional
    load_dotenv = None

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

from src.transform import (
    assign_missing_ids,
    clean_clients,
    clean_produits,
    clean_stock,
    clean_ventes,
    hash_dataframe,
    prepare_stock,
    prepare_ventes,
)
from src.utils import file_hash, read_file, row_hash, standardize_columns

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
SQL_DIR = Path(__file__).resolve().parents[1] / "sql"


def _execute_sql_file(cur, path: Path):
    sql = path.read_text(encoding="utf-8")
    cur.execute(sql)


def _insert_table(cur, table, columns, rows, conflict_clause=""):
    if not rows:
        return 0
    cols = ",".join(columns)
    query = f"INSERT INTO {table} ({cols}) VALUES %s {conflict_clause}"
    execute_values(cur, query, rows)
    return len(rows)


def _insert_log(cur, status, details):
    cur.execute(
        "INSERT INTO automation_logs (type, statut, details) VALUES (%s, %s, %s)",
        ("etl", status, details),
    )


def _file_already_processed(cur, file_hash_value: str) -> bool:
    cur.execute(
        "SELECT 1 FROM ingestion_files WHERE file_hash = %s AND status = 'succes'",
        (file_hash_value,),
    )
    return cur.fetchone() is not None


def _start_file(cur, meta: dict):
    cur.execute(
        """
        INSERT INTO ingestion_files (file_hash, file_name, file_size, file_type, status)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (file_hash) DO NOTHING
        """,
        (
            meta["file_hash"],
            meta["file_name"],
            meta["file_size"],
            meta["file_type"],
            "processing",
        ),
    )


def _finish_file(cur, file_hash_value: str, status: str, totals: dict, details: str):
    cur.execute(
        """
        UPDATE ingestion_files
        SET status = %s,
            rows_total = %s,
            rows_inserted = %s,
            rows_skipped = %s,
            details = %s,
            processed_at = NOW()
        WHERE file_hash = %s
        """,
        (
            status,
            totals.get("rows_total", 0),
            totals.get("rows_inserted", 0),
            totals.get("rows_skipped", 0),
            details,
            file_hash_value,
        ),
    )


def _existing_row_hashes(cur, table_name: str, hashes: list[str]) -> set[str]:
    if not hashes:
        return set()
    cur.execute(
        "SELECT row_hash FROM ingestion_rows WHERE table_name = %s AND row_hash = ANY(%s)",
        (table_name, hashes),
    )
    return {row[0] for row in cur.fetchall()}


def _insert_row_hashes(cur, table_name: str, file_hash_value: str, hashes: list[str]):
    if not hashes:
        return
    rows = [(table_name, h, file_hash_value) for h in hashes]
    execute_values(
        cur,
        "INSERT INTO ingestion_rows (table_name, row_hash, file_hash) VALUES %s ON CONFLICT DO NOTHING",
        rows,
    )


def _load_dataset(
    cur, dataset: str, patterns: list[str], mapping: dict, required: list
) -> list[dict]:
    files = []
    for pattern in patterns:
        files.extend(DATA_DIR.glob(pattern))
    loaded = []
    for path in sorted(files):
        file_hash_value = file_hash(path)
        meta = {
            "file_hash": file_hash_value,
            "file_name": path.name,
            "file_size": path.stat().st_size,
            "file_type": path.suffix.lower().lstrip("."),
        }
        if _file_already_processed(cur, file_hash_value):
            continue
        df = read_file(path)
        df = standardize_columns(df, mapping, required)
        loaded.append({"df": df, "meta": meta, "dataset": dataset})
    return loaded


def inserer_neon():
    if load_dotenv:
        load_dotenv()
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL manquant (ex: postgresql://user:pass@host/db)")

    mapping_ventes = {
        "id": "id",
        "venteid": "id",
        "date": "date",
        "datevente": "date",
        "produit": "produit",
        "article": "produit",
        "client": "client",
        "nomclient": "client",
        "montant": "montant",
        "montantdh": "montant",
        "total": "montant",
    }
    mapping_stock = {
        "produit": "produit",
        "article": "produit",
        "quantite": "quantite",
        "qty": "quantite",
        "seuilalerte": "seuil_alerte",
        "seuil": "seuil_alerte",
    }
    mapping_clients = {
        "id": "id",
        "clientid": "id",
        "nom": "nom",
        "client": "nom",
        "segment": "segment",
        "ville": "ville",
        "delaipaiement": "delai_paiement",
        "statut": "statut",
    }
    mapping_produits = {
        "id": "id",
        "produitid": "id",
        "produit": "produit",
        "categorie": "categorie",
        "marge": "marge",
        "prixachat": "prix_achat",
        "prixvente": "prix_vente",
    }

    try:
        with psycopg2.connect(database_url) as conn:
            with conn.cursor() as cur:
                _execute_sql_file(cur, SQL_DIR / "create_tables.sql")

                clients_files = _load_dataset(
                    cur,
                    "clients",
                    ["clients*.csv", "clients*.xlsx"],
                    mapping_clients,
                    ["id", "nom", "segment", "ville", "delai_paiement", "statut"],
                )
                produits_files = _load_dataset(
                    cur,
                    "produits",
                    ["produits*.csv", "produits*.xlsx"],
                    mapping_produits,
                    ["id", "produit", "categorie", "marge", "prix_achat", "prix_vente"],
                )

                clients = (
                    pd.concat([f["df"] for f in clients_files], ignore_index=True)
                    if clients_files
                    else pd.DataFrame(
                        columns=[
                            "id",
                            "nom",
                            "segment",
                            "ville",
                            "delai_paiement",
                            "statut",
                        ]
                    )
                )
                produits = (
                    pd.concat([f["df"] for f in produits_files], ignore_index=True)
                    if produits_files
                    else pd.DataFrame(
                        columns=[
                            "id",
                            "produit",
                            "categorie",
                            "marge",
                            "prix_achat",
                            "prix_vente",
                        ]
                    )
                )

                clients = clean_clients(clients)
                produits = clean_produits(produits)

                for entry in clients_files:
                    _start_file(cur, entry["meta"])
                for entry in produits_files:
                    _start_file(cur, entry["meta"])

                client_hashes = hash_dataframe(
                    clients,
                    ["id", "nom", "segment", "ville", "delai_paiement", "statut"],
                    row_hash,
                )
                existing_clients = _existing_row_hashes(cur, "clients", client_hashes)
                new_clients_mask = [h not in existing_clients for h in client_hashes]
                clients_new = clients.loc[new_clients_mask].drop_duplicates(
                    subset=["id"], keep="last"
                )
                client_hashes_new = hash_dataframe(
                    clients_new,
                    ["id", "nom", "segment", "ville", "delai_paiement", "statut"],
                    row_hash,
                )

                _insert_table(
                    cur,
                    "clients",
                    ["id", "nom", "segment", "ville", "delai_paiement", "statut"],
                    list(
                        clients_new[
                            [
                                "id",
                                "nom",
                                "segment",
                                "ville",
                                "delai_paiement",
                                "statut",
                            ]
                        ].itertuples(index=False)
                    ),
                    "ON CONFLICT (id) DO UPDATE SET nom = EXCLUDED.nom, segment = EXCLUDED.segment, ville = EXCLUDED.ville, delai_paiement = EXCLUDED.delai_paiement, statut = EXCLUDED.statut",
                )
                _insert_row_hashes(cur, "clients", "bulk", client_hashes_new)

                produit_hashes = hash_dataframe(
                    produits,
                    ["id", "produit", "categorie", "marge", "prix_achat", "prix_vente"],
                    row_hash,
                )
                existing_produits = _existing_row_hashes(
                    cur, "produits", produit_hashes
                )
                new_prod_mask = [h not in existing_produits for h in produit_hashes]
                produits_new = produits.loc[new_prod_mask].drop_duplicates(
                    subset=["id"], keep="last"
                )
                produit_hashes_new = hash_dataframe(
                    produits_new,
                    ["id", "produit", "categorie", "marge", "prix_achat", "prix_vente"],
                    row_hash,
                )

                _insert_table(
                    cur,
                    "produits",
                    ["id", "produit", "categorie", "marge", "prix_achat", "prix_vente"],
                    list(
                        produits_new[
                            [
                                "id",
                                "produit",
                                "categorie",
                                "marge",
                                "prix_achat",
                                "prix_vente",
                            ]
                        ].itertuples(index=False)
                    ),
                    "ON CONFLICT (id) DO UPDATE SET produit = EXCLUDED.produit, categorie = EXCLUDED.categorie, marge = EXCLUDED.marge, prix_achat = EXCLUDED.prix_achat, prix_vente = EXCLUDED.prix_vente",
                )
                _insert_row_hashes(cur, "produits", "bulk", produit_hashes_new)

                ventes_files = _load_dataset(
                    cur,
                    "ventes",
                    ["ventes*.csv", "ventes*.xlsx"],
                    mapping_ventes,
                    ["id", "date", "produit", "client", "montant"],
                )
                stock_files = _load_dataset(
                    cur,
                    "stock",
                    ["stock*.csv", "stock*.xlsx"],
                    mapping_stock,
                    ["produit", "quantite", "seuil_alerte"],
                )

                ventes = (
                    pd.concat([f["df"] for f in ventes_files], ignore_index=True)
                    if ventes_files
                    else pd.DataFrame(
                        columns=["id", "date", "produit", "client", "montant"]
                    )
                )
                stock = (
                    pd.concat([f["df"] for f in stock_files], ignore_index=True)
                    if stock_files
                    else pd.DataFrame(columns=["produit", "quantite", "seuil_alerte"])
                )

                ventes = clean_ventes(ventes)
                stock = clean_stock(stock)

                for entry in ventes_files:
                    _start_file(cur, entry["meta"])
                for entry in stock_files:
                    _start_file(cur, entry["meta"])

                ventes, ventes_details = prepare_ventes(ventes, clients, produits)
                stock, stock_details = prepare_stock(stock, produits)

                ventes = assign_missing_ids(cur, ventes)

                ventes_hashes = hash_dataframe(
                    ventes,
                    ["date", "montant", "client_id", "produit_id"],
                    row_hash,
                )
                existing_ventes = _existing_row_hashes(cur, "ventes", ventes_hashes)
                new_ventes_mask = [h not in existing_ventes for h in ventes_hashes]
                ventes_new = ventes.loc[new_ventes_mask].drop_duplicates(
                    subset=["id"], keep="last"
                )
                ventes_hashes_new = hash_dataframe(
                    ventes_new,
                    ["date", "montant", "client_id", "produit_id"],
                    row_hash,
                )

                _insert_table(
                    cur,
                    "ventes",
                    ["id", "date", "montant", "client_id", "produit_id"],
                    list(
                        ventes_new[
                            ["id", "date", "montant", "client_id", "produit_id"]
                        ].itertuples(index=False)
                    ),
                    "ON CONFLICT (id) DO UPDATE SET date = EXCLUDED.date, montant = EXCLUDED.montant, client_id = EXCLUDED.client_id, produit_id = EXCLUDED.produit_id",
                )
                _insert_row_hashes(cur, "ventes", "bulk", ventes_hashes_new)

                stock_hashes = hash_dataframe(
                    stock,
                    ["produit_id", "quantite", "seuil_alerte"],
                    row_hash,
                )
                existing_stock = _existing_row_hashes(cur, "stock", stock_hashes)
                new_stock_mask = [h not in existing_stock for h in stock_hashes]
                stock_new = stock.loc[new_stock_mask].drop_duplicates(
                    subset=["produit_id"], keep="last"
                )
                stock_hashes_new = hash_dataframe(
                    stock_new,
                    ["produit_id", "quantite", "seuil_alerte"],
                    row_hash,
                )

                _insert_table(
                    cur,
                    "stock",
                    ["produit_id", "quantite", "seuil_alerte"],
                    list(
                        stock_new[
                            ["produit_id", "quantite", "seuil_alerte"]
                        ].itertuples(index=False)
                    ),
                    "ON CONFLICT (produit_id) DO UPDATE SET quantite = EXCLUDED.quantite, seuil_alerte = EXCLUDED.seuil_alerte",
                )
                _insert_row_hashes(cur, "stock", "bulk", stock_hashes_new)

                kpi_daily = (
                    ventes.groupby("date", dropna=True)
                    .agg(total_ca=("montant", "sum"), nb_ventes=("id", "count"))
                    .reset_index()
                )
                kpi_daily["panier_moyen"] = kpi_daily["total_ca"] / kpi_daily[
                    "nb_ventes"
                ].replace(0, 1)

                _insert_table(
                    cur,
                    "kpi_daily",
                    ["date", "total_ca", "nb_ventes", "panier_moyen"],
                    list(
                        kpi_daily[
                            ["date", "total_ca", "nb_ventes", "panier_moyen"]
                        ].itertuples(index=False)
                    ),
                    "ON CONFLICT (date) DO UPDATE SET total_ca = EXCLUDED.total_ca, nb_ventes = EXCLUDED.nb_ventes, panier_moyen = EXCLUDED.panier_moyen",
                )

                _insert_log(
                    cur,
                    "succes",
                    f"ETL termine | ventes invalid client={ventes_details['invalid_client']} invalid produit={ventes_details['invalid_produit']} | stock invalid produit={stock_details['invalid_produit']}",
                )

                for entry in clients_files:
                    _finish_file(
                        cur,
                        entry["meta"]["file_hash"],
                        "succes",
                        {
                            "rows_total": len(entry["df"]),
                            "rows_inserted": len(clients_new),
                            "rows_skipped": len(entry["df"]) - len(clients_new),
                        },
                        "clients",
                    )
                for entry in produits_files:
                    _finish_file(
                        cur,
                        entry["meta"]["file_hash"],
                        "succes",
                        {
                            "rows_total": len(entry["df"]),
                            "rows_inserted": len(produits_new),
                            "rows_skipped": len(entry["df"]) - len(produits_new),
                        },
                        "produits",
                    )
                for entry in ventes_files:
                    _finish_file(
                        cur,
                        entry["meta"]["file_hash"],
                        "succes",
                        {
                            "rows_total": len(entry["df"]),
                            "rows_inserted": len(ventes_new),
                            "rows_skipped": len(entry["df"]) - len(ventes_new),
                        },
                        "ventes",
                    )
                for entry in stock_files:
                    _finish_file(
                        cur,
                        entry["meta"]["file_hash"],
                        "succes",
                        {
                            "rows_total": len(entry["df"]),
                            "rows_inserted": len(stock_new),
                            "rows_skipped": len(entry["df"]) - len(stock_new),
                        },
                        "stock",
                    )
    except Exception as exc:
        try:
            with psycopg2.connect(database_url) as conn:
                with conn.cursor() as cur:
                    _insert_log(cur, "echec", str(exc))
        except Exception:
            pass
        raise


def run_etl():
    inserer_neon()


if __name__ == "__main__":
    run_etl()
