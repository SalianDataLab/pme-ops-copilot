CREATE TABLE IF NOT EXISTS ventes (
  id INTEGER PRIMARY KEY,
  date DATE NOT NULL,
  montant NUMERIC NOT NULL,
  client_id TEXT NOT NULL,
  produit_id TEXT NOT NULL,
  CONSTRAINT ventes_client_fk FOREIGN KEY (client_id) REFERENCES clients (id),
  CONSTRAINT ventes_produit_fk FOREIGN KEY (produit_id) REFERENCES produits (id)
);

CREATE TABLE IF NOT EXISTS stock (
  produit_id TEXT PRIMARY KEY,
  quantite INTEGER NOT NULL,
  seuil_alerte INTEGER NOT NULL,
  CONSTRAINT stock_produit_fk FOREIGN KEY (produit_id) REFERENCES produits (id)
);

CREATE TABLE IF NOT EXISTS clients (
  id TEXT PRIMARY KEY,
  nom TEXT NOT NULL,
  segment TEXT NOT NULL,
  ville TEXT NOT NULL,
  delai_paiement INTEGER NOT NULL,
  statut TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS produits (
  id TEXT PRIMARY KEY,
  produit TEXT UNIQUE NOT NULL,
  categorie TEXT NOT NULL,
  marge NUMERIC NOT NULL,
  prix_achat NUMERIC NOT NULL,
  prix_vente NUMERIC NOT NULL
);

CREATE TABLE IF NOT EXISTS kpi_daily (
  date DATE PRIMARY KEY,
  total_ca NUMERIC NOT NULL,
  nb_ventes INTEGER NOT NULL,
  panier_moyen NUMERIC NOT NULL
);

CREATE TABLE IF NOT EXISTS automation_logs (
  id SERIAL PRIMARY KEY,
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  type TEXT NOT NULL,
  statut TEXT NOT NULL,
  details TEXT
);

CREATE TABLE IF NOT EXISTS ingestion_files (
  id SERIAL PRIMARY KEY,
  file_hash TEXT UNIQUE NOT NULL,
  file_name TEXT NOT NULL,
  file_size BIGINT NOT NULL,
  file_type TEXT NOT NULL,
  status TEXT NOT NULL,
  rows_total INTEGER DEFAULT 0,
  rows_inserted INTEGER DEFAULT 0,
  rows_skipped INTEGER DEFAULT 0,
  details TEXT,
  processed_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS ingestion_rows (
  id SERIAL PRIMARY KEY,
  table_name TEXT NOT NULL,
  row_hash TEXT NOT NULL,
  file_hash TEXT NOT NULL,
  created_at TIMESTAMP NOT NULL DEFAULT NOW(),
  CONSTRAINT ingestion_rows_unique UNIQUE (table_name, row_hash)
);
