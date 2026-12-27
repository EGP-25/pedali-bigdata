#!/usr/bin/env bash
# Compile GraphX sans Maven : le compilateur Scala 2.12 est dans jobs/scala/lib.
set -euo pipefail
ROOT="${PEDALI_HOME:-/opt/pedali}"
SRC="$ROOT/jobs/scala/src/main/scala/ma/pedali/GraphXAnalysis.scala"
LIB="$ROOT/jobs/scala/lib"
OUT="$ROOT/jobs/scala/target"
CLASSES="$OUT/classes"
JAR="$OUT/pedali-graphx-1.0.0.jar"

mkdir -p "$CLASSES"
CP="$LIB/scala-compiler-2.12.18.jar:$LIB/scala-reflect-2.12.18.jar:$LIB/scala-library-2.12.18.jar:/opt/spark/jars/*"

/opt/java/openjdk/bin/java -cp "$CP" scala.tools.nsc.Main \
  -classpath "/opt/spark/jars/*:$LIB/scala-library-2.12.18.jar" \
  -d "$CLASSES" \
  "$SRC"

rm -f "$JAR"
( cd "$CLASSES" && /opt/java/openjdk/bin/jar cf "$JAR" . )
echo "JAR : $JAR"
