# Télécharge les JARs Spark (S3A, Kafka, Delta, GraphFrames) hors du build Docker.
$ErrorActionPreference = "Stop"
$dest = Join-Path (Split-Path -Parent $PSScriptRoot) "docker\spark\jars"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
$files = @{
  "hadoop-aws-3.3.4.jar" = "https://repo1.maven.org/maven2/org/apache/hadoop/hadoop-aws/3.3.4/hadoop-aws-3.3.4.jar"
  "aws-java-sdk-bundle-1.12.262.jar" = "https://repo1.maven.org/maven2/com/amazonaws/aws-java-sdk-bundle/1.12.262/aws-java-sdk-bundle-1.12.262.jar"
  "spark-sql-kafka-0-10_2.12-3.5.3.jar" = "https://repo1.maven.org/maven2/org/apache/spark/spark-sql-kafka-0-10_2.12/3.5.3/spark-sql-kafka-0-10_2.12-3.5.3.jar"
  "spark-token-provider-kafka-0-10_2.12-3.5.3.jar" = "https://repo1.maven.org/maven2/org/apache/spark/spark-token-provider-kafka-0-10_2.12/3.5.3/spark-token-provider-kafka-0-10_2.12-3.5.3.jar"
  "kafka-clients-3.4.1.jar" = "https://repo1.maven.org/maven2/org/apache/kafka/kafka-clients/3.4.1/kafka-clients-3.4.1.jar"
  "commons-pool2-2.11.1.jar" = "https://repo1.maven.org/maven2/org/apache/commons/commons-pool2/2.11.1/commons-pool2-2.11.1.jar"
  "delta-spark_2.12-3.2.1.jar" = "https://repo1.maven.org/maven2/io/delta/delta-spark_2.12/3.2.1/delta-spark_2.12-3.2.1.jar"
  "delta-storage-3.2.1.jar" = "https://repo1.maven.org/maven2/io/delta/delta-storage/3.2.1/delta-storage-3.2.1.jar"
  "graphframes-0.8.4-spark3.5-s_2.12.jar" = "https://repos.spark-packages.org/graphframes/graphframes/0.8.4-spark3.5-s_2.12/graphframes-0.8.4-spark3.5-s_2.12.jar"
}
foreach ($name in $files.Keys) {
  Write-Host "GET $name"
  curl.exe -fsSL -o (Join-Path $dest $name) $files[$name]
}
Write-Host "JARs prêts dans $dest"
