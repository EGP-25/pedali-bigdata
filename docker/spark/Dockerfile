# Image unique Master / Workers / History / Jupyter / jobs
# Spark 3.5.3 · Scala 2.12 · Java 17 · Delta 3.2.1 · GraphFrames 0.8.4
FROM apache/spark:3.5.3-scala2.12-java17-python3-ubuntu

USER root

# JARs téléchargés sur l'hôte : le build Docker n'a pas besoin d'accès Maven
COPY docker/spark/jars/*.jar /opt/spark/jars/

COPY docker/spark/requirements.txt /tmp/requirements.txt
RUN pip3 install --no-cache-dir --retries 10 --timeout 120 --trusted-host pypi.org --trusted-host files.pythonhosted.org -r /tmp/requirements.txt

COPY docker/spark/spark-defaults.conf /opt/spark/conf/spark-defaults.conf

RUN mkdir -p /opt/spark/events /opt/pedali /home/spark/work \
    && chown -R spark:spark /opt/spark/events /opt/pedali /home/spark

ENV SPARK_HOME=/opt/spark \
    PATH="/opt/spark/bin:/opt/spark/sbin:${PATH}" \
    PYTHONPATH="/opt/pedali/jobs" \
    PYSPARK_PYTHON=python3

WORKDIR /opt/pedali
