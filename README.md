# PME Ops Copilot

Un copilote operations pour PME marocaine (ex: import/export alimentaire): il transforme des fichiers bruts (souvent sales) en indicateurs fiables, dashboards executifs et automatisations qui reduisent le risque operationnel.

En 2 minutes, un dirigeant voit l'essentiel: tendances du CA, moteurs de croissance (produits/clients) et alertes de risque (stock, clients).

## Impact business

- Visibilite claire du CA, des tendances et des meilleurs clients/produits.
- Alerte stock quotidienne pour eviter les ruptures.
- Resume executif hebdomadaire avec actions prioritaires.

## Ce que le projet prouve

- Donnees sales et heterogenes traitees automatiquement.
- Dedup et idempotence (meme fichier envoye deux fois).
- Donnees normalisees et logs d'automatisation.
- Automatisation n8n complete (ingestion, alerte, resume IA).

## Preuves rapides

- Ingestion de CSV/XLSX heterogenes (colonnes variables, montants au format libre).
- Donnees normalisees en base avec logs (automation_logs + ingestion_files).

## Flux du projet (simple)

Fichiers Excel/CSV -> ETL Python -> Neon -> Metabase + n8n -> Email executif

## Dashboards (CEO)

Vue CEO (CA, tendances, top produits/clients):
![Dashboard CEO](images/metabase-vue-ceo.png)

Vue Risques (stock critique + clients a risque):
![Dashboard Risques](images/metabase-vue-critique.png)

## Workflows n8n (explications courtes)

Workflow 1 - Ingestion ETL: lance l'ETL automatiquement, avec retries et logs.
![Workflow 1](images/n8n-workflow-1.png)

Workflow 2 - Alerte stock: envoie un email si un produit passe sous le seuil.
![Workflow 2](images/n8n-workflow-2.png)

Workflow 3 - Resume IA: resume hebdo avec chiffres + actions prioritaires.
![Workflow 3](images/n8n-workflow-3.png)

## Execution rapide

1) Renseigner `DATABASE_URL` dans `.env`.
2) Charger les donnees:

```bash
python -m src.etl
```

3) Lancer l'API:

```bash
uvicorn src.main:app --reload
```

4) Activer les workflows n8n (credentials Postgres / OpenAI / Resend).
5) Ouvrir Metabase et consulter les dashboards.
