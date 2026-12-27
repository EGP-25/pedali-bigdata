# Démarre le socle Pedali et prépare le lake + l'historique batch.
$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path ".\.env")) {
  throw "Fichier .env absent : copier .env.example en .env et choisir les mots de passe."
}
if (-not (Test-Path ".\data\stations.json")) {
  python .\data\generate_stations.py
}
if (-not (Test-Path ".\data\trips_history.jsonl")) {
  python .\producer\producer.py --mode file --n 50000
}

docker compose up -d --build kafka minio spark-master spark-worker-1 spark-worker-2 spark-history jupyter dashboard
docker compose up kafka-init minio-init

Write-Host ""
Write-Host "Spark Master UI : http://localhost:8080"
Write-Host "MinIO console   : http://localhost:9001   (identifiants de .env)"
Write-Host "Jupyter         : http://localhost:8888   (jeton de .env)"
Write-Host "Dashboard       : http://localhost:8050"
Write-Host "History Server  : http://localhost:18080"
