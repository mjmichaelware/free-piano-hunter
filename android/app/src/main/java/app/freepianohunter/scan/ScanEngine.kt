package app.freepianohunter.scan

import android.content.Context
import app.freepianohunter.classify.Catalog
import app.freepianohunter.classify.Classifier
import app.freepianohunter.data.AppSettings
import app.freepianohunter.data.HunterDb
import app.freepianohunter.data.Listing
import app.freepianohunter.data.SettingsStore
import app.freepianohunter.data.SourceStatus
import app.freepianohunter.net.PoliteHttp
import app.freepianohunter.notify.Notifier
import com.google.gson.JsonParser
import java.time.LocalDateTime
import java.time.format.DateTimeFormatter

object ScanEngine {
    private val terms = listOf(
        "piano", "keyboard", "digital piano", "electric piano", "electronic piano",
        "electronic keyboard", "digital keyboard", "electric keyboard",
        "yamaha", "casio", "roland", "korg", "kawai", "clavinova", "privia",
        "alesis", "donner", "88 key", "88-key", "full size keys",
        "weighted", "hammer action", "graded hammer", "GHA", "progressive hammer",
        "synth", "synthesizer", "midi",
    )
    private val stamp = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss")

    @Synchronized
    fun run(context: Context, trigger: String): String {
        val settingsStore = SettingsStore(context)
        var settings = settingsStore.load()
        val db = HunterDb(context)
        val started = now()
        if (!settings.hasZip) {
            val summary = "Set a ZIP code in Settings before scanning."
            db.recordRun(started, now(), trigger, false, summary)
            return summary
        }
        val http = PoliteHttp()
        settings = ensureCoordinates(http, settingsStore, settings)
        val specs = Catalog.load(context)
        val notifier = Notifier(context)
        var matches = 0
        var possibles = 0
        var rejected = 0
        val failures = mutableListOf<String>()

        fun ingest(name: String, rows: List<Listing>, result: SourceResult, fetchCraigslistDetails: Boolean) {
            db.saveSource(SourceStatus(name, result.status, result.detail.ifBlank { result.status }, result.checked, now()))
            if (result.status != "ok") failures += "$name: ${result.detail.ifBlank { result.status }}"
            for (item in rows) {
                if (!item.potential) continue
                val text = item.title + " " + item.description
                if (name != "craigslist" && !HtmlUtil.relevant.containsMatchIn(text)) continue
                val dist = item.distanceMiles
                if (dist != null && dist > settings.radiusMiles) continue
                if (fetchCraigslistDetails && item.source == "craigslist" && "craigslist" !in http.blocked) {
                    try {
                        CraigslistSource.fetchDetail(http, item)
                    } catch (_: Exception) {
                    }
                }
                val previous = db.getListing(item.key)
                Classifier.apply(item, Classifier.classify(item, specs))
                item.notified = previous?.notified == true
                db.upsert(item, now())
                when (item.status) {
                    "match" -> matches += 1
                    "possible" -> possibles += 1
                    else -> rejected += 1
                }
                if (item.status in setOf("match", "possible") && !item.notified) {
                    notifier.notifyListing(item)
                    db.markNotified(item.key)
                }
            }
        }

        try {
            val (rows, result) = CraigslistSource.collect(http, settings, terms)
            ingest("craigslist", rows, result, true)
        } catch (exc: Exception) {
            val detail = exc.message ?: "Craigslist failed"
            db.saveSource(SourceStatus("craigslist", "failed", detail, 0, now()))
            failures += "craigslist: $detail"
        }

        fun runHtml(name: String, block: () -> Pair<List<Listing>, SourceResult>) {
            try {
                val (rows, result) = block()
                ingest(name, rows, result, false)
            } catch (exc: Exception) {
                val detail = exc.message ?: "$name failed"
                db.saveSource(SourceStatus(name, "failed", detail, 0, now()))
                failures += "$name: $detail"
            }
        }
        runHtml("offerup") { OfferUpSource.collect(http, settings) }
        runHtml("trashnothing") { TrashNothingSource.collect(http, settings) }
        runHtml("nextdoor") { NextdoorSource.collect(http, settings) }

        val complete = failures.isEmpty()
        val summary = buildString {
            append("matches=$matches possible=$possibles rejected=$rejected")
            if (failures.isNotEmpty()) append(" | ").append(failures.joinToString(" | "))
        }
        db.recordRun(started, now(), trigger, complete, summary)
        db.close()
        return summary
    }

    fun shouldRunScheduled(now: LocalDateTime = LocalDateTime.now(), lastStarted: String?): Boolean {
        val hour = now.hour
        if (hour in 8..21) return true
        if (hour in setOf(0, 3, 6)) {
            if (lastStarted.isNullOrBlank()) return true
            return try {
                val last = LocalDateTime.parse(lastStarted, stamp)
                last.toLocalDate() != now.toLocalDate() || last.hour != hour
            } catch (_: Exception) {
                true
            }
        }
        return false
    }

    private fun ensureCoordinates(http: PoliteHttp, store: SettingsStore, settings: AppSettings): AppSettings {
        if (settings.hasCoordinates) return settings
        return try {
            val response = http.get("geocode", "https://api.zippopotam.us/us/${settings.zip}")
            if (response.status != 200) return settings
            val places = JsonParser.parseString(response.body).asJsonObject.getAsJsonArray("places")
            if (places == null || places.size() == 0) return settings
            val place = places[0].asJsonObject
            val lat = place.get("latitude").asDouble
            val lon = place.get("longitude").asDouble
            store.saveCoordinates(lat, lon)
            settings.copy(lat = lat, lon = lon)
        } catch (_: Exception) {
            settings
        }
    }

    private fun now(): String = LocalDateTime.now().format(stamp)
}
