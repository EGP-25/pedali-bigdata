# Pedali.ma — plateforme Big Data

Chaîne analytique d'un service de vélos et trottinettes en libre-service à Casablanca, Rabat, Marrakech et Tanger. Elle complète l'API et PostgreSQL sans les solliciter.

```
producer.py ──► Kafka « trips » (3 partitions)
                   │
                   ├──► Bronze   JSON bruts
                   │
                   └──► qualification ──► Silver   Parquet dédoublonné et enrichi
                              │              ├──► Gold  fenêtres tumbling (Delta)
                              │              ├──► Gold  taux glissants     (Delta)
                              │              ├──► Gold  sessions usagers   (Delta)
                              │              └──► audit de complétude
                              └──► quarantaine (messages invalides et motif)

historique batch ──► Silver trips_history ──► GraphFrames / GraphX ──► Gold graph_analysis
                                                                          │
                                               tableau de bord  ◄─────────┘
```

## Versions

| Composant | Version |
|---|---|
| Apache Spark | 3.5.3, Scala 2.12, Java 17 |
| Apache Kafka | 3.8.1, mode KRaft |
| Delta Lake | 3.2.1 |
| GraphFrames | 0.8.4-spark3.5-s_2.12 |
| GraphX | 3.5.3, fourni avec Spark |
| Hadoop AWS (S3A) | 3.3.4 |
| MinIO | RELEASE.2025-09-07, image figée par empreinte |
| Python | 3.11 (producteur, tableau de bord), 3.10 (image Spark) |

GraphFrames doit correspondre à la version de Spark **et** de Scala. Ses JARs sont copiés dans l'image par `scripts/download_jars.ps1` ; l'équivalent en ligne de commande est `--packages graphframes:graphframes:0.8.4-spark3.5-s_2.12 --repositories https://repos.spark-packages.org`.

## Démarrage

Prérequis : Docker Desktop avec 8 Go de RAM, Python 3.11, et Bash (Git Bash sous Windows) pour les scripts `.sh`.

```powershell
copy .env.example .env          # puis choisir ses mots de passe
powershell -File scripts/download_jars.ps1
powershell -File scripts/bootstrap.ps1
docker compose --profile stream up -d producer
bash scripts/run_all.sh         # rejoue les six parties
```

| Interface | Adresse |
|---|---|
| Spark Master | http://localhost:8080 |
| Spark History | http://localhost:18080 |
| Console MinIO | http://localhost:9001 (identifiants de `.env`) |
| Jupyter | http://localhost:8888 (jeton de `.env`) |
| Tableau de bord | http://localhost:8050 |

## Tableau de bord

Le tableau de bord utilise React et Tailwind CSS. La page d'accueil est sur http://localhost:8050 et le cockpit sur http://localhost:8050/cockpit. Il lit les données Gold et l'inventaire du lac via l'API FastAPI.

```powershell
cd dashboard/web
npm ci
npm run build
cd ../..
docker cp dashboard/dist/. pedali-dashboard:/app/dist/
```

Le build est écrit dans `dashboard/dist` et inclus dans l'image lors de sa construction.

## Lancer un job

```bash
docker exec pedali-spark-master bash /opt/pedali/scripts/submit.sh <job> [options]
```

Sous Git Bash, exporter d'abord `MSYS_NO_PATHCONV=1`.

| Partie | Job | Rôle |
|---|---|---|
| 1 | `01_cluster.py` | session et identité du cluster |
| 2 | `02_rdd_batch.py` | indicateurs en RDD, lineage |
| 3 | `03_sql_dataframes.py` | DataFrame, SQL, UDF, Parquet, `explain`, mesures |
| 4 | `04_streaming.py --seconds 100` | console, Bronze, trois modes de sortie, watermark |
| 4 | `04_streaming.py --bronze-catchup` | complète Bronze jusqu'à la fin du topic et contrôle chaque offset |
| 5 | `05_pipeline.py` | Silver, quarantaine, trois tables Gold |
| 5 | `05b_gold_audit.py` | relecture Delta et `DESCRIBE HISTORY` |
| 5 | `05c_reconcile.py` | audit de complétude |
| 6 | `06_graphframes.py` | motifs, soldes, PageRank, missions camion |
| 6 | `--graphx` | GraphX en Scala, après `scripts/compile_graphx.sh` |
| 6 | `06b_compare_graphs.py` | comparaison des deux API |
| 6 | `06c_visualize.py --city Marrakech` | carte du réseau |
| – | `export_dashboard.py` | instantané du tableau de bord |

`05_pipeline.py` tourne jusqu'à `SIGTERM`. `--drain` traite tout le retard disponible puis s'arrête.

## Organisation du lake

```
lake/
  bronze/stations/  bronze/history/  bronze/trips_raw/
  silver/trips_history/          batch, partitionné par city
  silver/trips_clean/            streaming, partitionné par city et event_date
  silver/trips_quarantine/       messages rejetés avec leur motif
  gold/kpi_city_10min/           Delta, fenêtre tumbling de 10 min
  gold/kpi_rates_sliding/        Delta, fenêtre 10 min glissant de 5 min
  gold/user_sessions/            Delta, sessions avec 5 min d'inactivité
  gold/graph_exchange/           sommets et arêtes partagés avec GraphX
  gold/graph_analysis/result_type=<type>/city=<ville>/
  gold/dashboard/snapshot.json
  checkpoints/
```

## Choix de conception

- **Identifiants uniques.** Chaque session du producteur a son préfixe de `trip_id`. Sans lui, un redémarrage réutilise les mêmes identifiants et le dédoublonnage supprime de vrais trajets.
- **Retard réaliste.** Un événement en retard garde un `event_time` exact et part plus tard. La fin d'un trajet est publiée quand elle a lieu.
- **Un seul dédoublonnage.** Les tables Gold lisent Silver en streaming, donc elles portent sur les mêmes trajets.
- **Horloges futures rejetées avant le watermark.** Une borne mal réglée ferait sinon écarter tous les événements suivants.
- **`failOnDataLoss=true`.** Si Kafka a purgé des offsets non lus, le pipeline s'arrête au lieu de l'ignorer.
- **Offsets reflétés dans un consumer group.** Spark ne valide pas ses offsets dans Kafka. Le pipeline les copie dans `pedali-silver-monitor` pour lire le retard avec `kafka-consumer-groups.sh --describe`. La reprise ne dépend que du checkpoint.

## Audit de complétude

`05c_reconcile.py` relit Kafka jusqu'au dernier offset validé et vérifie :

```
messages lus = Silver + doublons + retards + quarantaine
```

Un événement n'est classé « retard » que s'il est sous le watermark de son micro-batch, relu dans le checkpoint. Tout autre absent est une perte inexpliquée et fait échouer le job.

## Preuve de reprise

```bash
bash scripts/preuve_reprise.sh
```

Le script tue le driver par `kill -9`, audite, laisse le producteur seul deux minutes, relance le pipeline, puis audite à nouveau.

## Tests

```bash
pytest tests/test_producer.py tests/test_rebalancing.py       # sur l'hôte
docker exec pedali-spark-master bash -c 'cd /opt/pedali && PYTHONPATH=/opt/spark/python:$(ls /opt/spark/python/lib/py4j-*.zip) python3 -m pytest tests/test_transforms.py tests/test_streaming.py -p no:cacheprovider'
```

La CI GitHub (`.github/workflows/ci.yml`) lance les tests, valide Docker Compose et compile le tableau de bord.

## Preuves

Les journaux sont dans `preuves/logs/`, les mesures dans `preuves/metrics/` et les captures dans `preuves/captures/`.

| Preuve demandée | Fichier |
|---|---|
| Master et deux Workers | `captures/spark_master_ui.png` |
| DAG des parties 2 et 3 | `captures/spark_partie2_dag.png`, `captures/spark_partie3_dag_join.png` |
| `explain(True)` | `logs/partie3_explain.txt` |
| Micro-batches | `logs/submit_04_streaming.log`, `captures/preuve_microbatches.png` |
| Contenu du lake (`mc ls --recursive`) | `logs/mc_ls_recursive.txt`, refait par `scripts/preuve_lake.sh` |
| `DESCRIBE HISTORY` | `logs/partie5_gold_audit.txt` |
| Offsets du checkpoint autour de la reprise | `logs/checkpoint_offsets.txt` |
| Consumer group | `logs/consumer_group_*.txt` |
| Reprise sans perte ni doublon | `logs/partie5_reconciliation_*.txt` |
| Graphes | `logs/partie6_*.txt`, `captures/reseau_marrakech.png` |

## Limites connues

- Un seul broker Kafka et un seul nœud MinIO : pas de haute disponibilité.
- Le trafic interne n'est pas chiffré, ce qui convient à une démonstration locale uniquement.
- Un événement arrivé après le watermark reste dans Bronze mais n'entre pas dans Silver.
