package ma.pedali

import org.apache.spark.graphx.{Edge, Graph, VertexId}
import org.apache.spark.graphx.lib.ShortestPaths
import org.apache.spark.rdd.RDD
import org.apache.spark.sql.{SaveMode, SparkSession}
import org.apache.spark.sql.functions._

/**
 * Partie 6 — analyse GraphX du réseau stations–trajets Pedali.
 *
 * Entrées Parquet exportées par le job GraphFrames :
 *   s3a://lake/gold/graph_exchange/vertices
 *   s3a://lake/gold/graph_exchange/edges_global
 *
 * Sorties :
 *   s3a://lake/gold/graph_analysis/result_type=graphx_*
 *
 * Deux centralités sont calculées : le PageRank structurel, comparable à celui de
 * GraphFrames, et un PageRank pondéré par le nombre de trajets.
 */
object GraphXAnalysis {

  val Lake = "s3a://lake"
  val VerticesPath = s"$Lake/gold/graph_exchange/vertices"
  val EdgesPath = s"$Lake/gold/graph_exchange/edges_global"

  val Gares: Map[String, String] = Map(
    "Casablanca" -> "S-CAS-001",
    "Rabat" -> "S-RAB-001",
    "Marrakech" -> "S-MAR-010",
    "Tanger" -> "S-TAN-001"
  )

  // Mêmes paramètres que jobs/common/config.py : les temps et scores sont comparables.
  val Tolerance = 0.001
  val ResetProb = 0.15

  /**
   * PageRank pondéré : une station transmet son score au prorata des trajets de
   * chaque arête. Itération jusqu'à une variation maximale inférieure à `tol`.
   */
  def weightedPageRank[V: scala.reflect.ClassTag](
      graph: Graph[V, (Int, Double, Double)], tol: Double, maxIter: Int = 100): (RDD[(VertexId, Double)], Int) = {
    val outTrips = graph.aggregateMessages[Double](ctx => ctx.sendToSrc(ctx.attr._1.toDouble), _ + _)
    val shares = graph
      .outerJoinVertices(outTrips)((_, _, total) => total.getOrElse(0.0))
      .mapTriplets(t => t.attr._1 / t.srcAttr)
      .cache()
    var ranks = shares.mapVertices((_, _) => 1.0).cache()
    var delta = Double.MaxValue
    var iterations = 0
    while (delta > tol && iterations < maxIter) {
      val received = ranks.aggregateMessages[Double](ctx => ctx.sendToDst(ctx.srcAttr * ctx.attr), _ + _)
      val next = ranks
        .outerJoinVertices(received)((_, _, sum) => ResetProb + (1 - ResetProb) * sum.getOrElse(0.0))
        .cache()
      delta = ranks.vertices.innerJoin(next.vertices)((_, a, b) => math.abs(a - b)).map(_._2).max()
      // Matérialiser les arêtes avant de libérer l'ancien graphe, sinon Spark recalcule toute la chaîne.
      next.edges.foreachPartition((_: Iterator[Edge[Double]]) => ())
      ranks.unpersist(blocking = false)
      ranks = next
      iterations += 1
    }
    shares.unpersist(blocking = false)
    (ranks.vertices, iterations)
  }

  def main(args: Array[String]): Unit = {
    val spark = SparkSession.builder()
      .appName("pedali-partie6-graphx")
      .config("spark.sql.shuffle.partitions", "4")
      .config("spark.sql.session.timeZone", "UTC")
      .getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    val sc = spark.sparkContext
    import spark.implicits._

    val t0 = System.nanoTime()

    val verticesDf = spark.read.parquet(VerticesPath)
    val edgesDf = spark.read.parquet(EdgesPath)

    // VertexId Long stable : ordre lexicographique des station_id
    val indexed = verticesDf
      .select("id", "name", "city", "zone_type", "capacity")
      .orderBy("id")
      .rdd
      .zipWithIndex()
      .map { case (row, idx) =>
        val stationId = row.getString(0)
        (stationId, (idx + 1L, row.getString(1), row.getString(2), row.getString(3), row.getInt(4)))
      }
    indexed.persist()

    val idMap = indexed.collectAsMap()
    val idMapBc = sc.broadcast(idMap)

    val vertices: RDD[(VertexId, (String, String, String, String, Int))] =
      indexed.map { case (stationId, meta) =>
        (meta._1, (stationId, meta._2, meta._3, meta._4, meta._5))
      }

    // Peu de partitions : le graphe tient en mémoire, chaque itération coûte surtout des tâches.
    val edges: RDD[Edge[(Int, Double, Double)]] = edgesDf
      .select("src", "dst", "trip_count", "avg_duration_s", "avg_distance_km")
      .rdd
      .flatMap { row =>
        val src = row.getString(0)
        val dst = row.getString(1)
        val map = idMapBc.value
        if (map.contains(src) && map.contains(dst)) {
          val trips = row.getAs[Number]("trip_count").intValue()
          val dur = Option(row.getAs[Number]("avg_duration_s")).map(_.doubleValue()).getOrElse(0.0)
          val dist = Option(row.getAs[Number]("avg_distance_km")).map(_.doubleValue()).getOrElse(0.0)
          Some(Edge(map(src)._1, map(dst)._1, (trips, dur, dist)))
        } else None
      }

    val graph = Graph(vertices, edges.coalesce(4)).cache()
    println(s"GraphX vertices=${graph.numVertices} edges=${graph.numEdges}")

    val degrees = graph.degrees
    val inDeg = graph.inDegrees
    val outDeg = graph.outDegrees

    val tPr = System.nanoTime()
    val ranks = graph.pageRank(Tolerance, ResetProb).vertices.cache()
    ranks.count()
    val prSeconds = (System.nanoTime() - tPr) / 1e9

    val tWpr = System.nanoTime()
    val (weightedRanks, iterations) = weightedPageRank(graph, Tolerance)
    val wprSeconds = (System.nanoTime() - tWpr) / 1e9

    val cc = graph.connectedComponents().vertices

    val landmarks: Array[VertexId] = Gares.values.flatMap(idMap.get).map(_._1).toArray
    val sp = ShortestPaths.run(graph, landmarks).vertices

    val metrics = vertices
      .leftOuterJoin(degrees)
      .leftOuterJoin(inDeg)
      .leftOuterJoin(outDeg)
      .leftOuterJoin(ranks)
      .leftOuterJoin(cc)
      .leftOuterJoin(weightedRanks)
      .map { case (vid, ((((((info, deg), inD), outD), pr), comp), wpr)) =>
        val (sid, name, city, zone, cap) = info
        (
          sid,
          name,
          city,
          zone,
          cap,
          vid,
          deg.getOrElse(0),
          inD.getOrElse(0),
          outD.getOrElse(0),
          pr.getOrElse(0.0),
          comp.getOrElse(-1L),
          wpr.getOrElse(0.0)
        )
      }
      .toDF(
        "id", "name", "city", "zone_type", "capacity", "vertex_id",
        "degree", "in_degree", "out_degree", "pagerank", "component", "weighted_pagerank"
      )
      .coalesce(1)
      .cache()

    val spRows = sp.flatMap { case (vid, distMap) =>
      distMap.map { case (landmark, dist) => (vid, landmark, dist) }
    }.toDF("vertex_id", "landmark_id", "distance")

    val landmarkDf = spark.createDataset(Gares.toSeq).toDF("city_gare", "station_id")
      .join(
        metrics.select(col("id").as("station_id"), col("vertex_id").as("landmark_id"), col("name").as("landmark_name")),
        Seq("station_id")
      )

    val shortest = spRows
      .join(metrics.select("vertex_id", "id", "name", "city"), Seq("vertex_id"))
      .join(landmarkDf, Seq("landmark_id"))
      .select(
        col("id"),
        col("name"),
        col("city"),
        col("landmark_name"),
        col("city_gare"),
        col("distance")
      )

    metrics.write.mode(SaveMode.Overwrite).partitionBy("city").parquet(s"$Lake/gold/graph_analysis/result_type=graphx_metrics")
    shortest.coalesce(1).write.mode(SaveMode.Overwrite).partitionBy("city").parquet(s"$Lake/gold/graph_analysis/result_type=graphx_shortest")

    println("=== Top PageRank GraphX ===")
    metrics.orderBy(col("pagerank").desc).show(10, truncate = false)
    println("=== Top PageRank pondéré par les trajets ===")
    metrics.select("id", "name", "city", "weighted_pagerank", "pagerank")
      .orderBy(col("weighted_pagerank").desc).show(10, truncate = false)

    println("=== Composantes connexes ===")
    metrics.groupBy("city", "component").count().orderBy(col("city"), col("count").desc).show(20, false)

    println("=== Plus courts chemins vers la gare (extrait) ===")
    shortest.filter(col("city") === col("city_gare"))
      .groupBy("city", "landmark_name", "distance").count().orderBy("city", "distance").show(30, false)

    val elapsed = (System.nanoTime() - t0) / 1e9
    println(f"PageRank GraphX : $prSeconds%.3f s")
    println(f"PageRank pondéré : $wprSeconds%.3f s ($iterations itérations)")
    println(f"Temps total     : $elapsed%.3f s")

    // Mesures relues par le rapport ; Locale.ROOT garantit le point décimal du JSON.
    val json = "{\"pagerank_s\": %.3f, \"weighted_pagerank_s\": %.3f, \"iterations\": %d, \"total_s\": %.3f}"
      .formatLocal(java.util.Locale.ROOT, prSeconds, wprSeconds, iterations, elapsed)
    val home = sys.env.getOrElse("PEDALI_HOME", "/opt/pedali")
    java.nio.file.Files.write(
      java.nio.file.Paths.get(home, "preuves", "metrics", "partie6_graphx.json"), json.getBytes("UTF-8"))

    spark.stop()
  }
}
