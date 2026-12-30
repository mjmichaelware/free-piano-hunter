package app.freepianohunter.scan

import app.freepianohunter.data.AppSettings
import app.freepianohunter.data.Listing
import app.freepianohunter.net.PoliteHttp
import app.freepianohunter.net.SourceException
import org.jsoup.Jsoup
import java.net.URLEncoder
import java.time.LocalDateTime
import java.time.ZoneOffset

object TrashNothingSource {
    private val terms = listOf(
        "", "piano", "keyboard", "yamaha", "casio", "roland", "korg", "kawai",
        "clavinova", "privia", "alesis", "donner", "weighted", "88", "synth",
    )

    fun urls(groupSlug: String): List<String> {
        val group = HtmlUtil.requireSlug(groupSlug, "city slug")
        val base = "https://trashnothing.com/$group/browse"
        return terms.map { term ->
            if (term.isEmpty()) base else "$base?search=" + URLEncoder.encode(term, "UTF-8")
        }
    }

    fun parse(body: String, url: String, settings: AppSettings): List<Listing> {
        val soup = Jsoup.parse(body)
        val head = soup.selectFirst(".location-name")
        val container = soup.selectFirst("#results-container")
        if (head == null && container == null) {
            throw SourceException("Trash Nothing did not return a public group browse page: $url")
        }
        val anchors = soup.select("a.post-list-item")
        if (anchors.isEmpty()) {
            val text = soup.text()
            if ("No posts found" in text) return emptyList()
            if (container != null && HtmlUtil.clean(container.text()).isEmpty()) return emptyList()
            throw SourceException("Trash Nothing results could not be parsed: $url")
        }
        val rows = mutableListOf<Listing>()
        for (anchor in anchors) {
            val match = Regex("/post/(\\d+)").find(anchor.attr("href")) ?: continue
            val id = match.groupValues[1]
            val titleEl = anchor.selectFirst(".post-title")
            titleEl?.select(".sr-only")?.remove()
            val title = HtmlUtil.clean(titleEl?.text())
            if (title.isEmpty()) throw SourceException("Trash Nothing post is missing its title: $url")
            if (!anchor.classNames().contains("offer")) continue
            val snippet = HtmlUtil.clean(anchor.selectFirst(".post-snippet")?.text())
            val location = Regex("\\(([^()]*)\\)\\s*$").find(title)?.groupValues?.get(1)
            val href = anchor.attr("href").substringBefore("?")
            val item = HtmlUtil.listing(
                "trashnothing",
                id,
                title,
                0.0,
                location,
                if (href.startsWith("http")) href else "https://trashnothing.com$href",
            )
            item.description = snippet
            item.freeConfirmed = true
            item.potential = true
            item.age = HtmlUtil.clean(anchor.selectFirst(".post-date")?.text()).ifBlank { null }
            item.imageUrls = anchor.select("img[src]").map { it.attr("src") }.take(2).toMutableList()
            var pos = body.indexOf("post_id:$id,")
            while (pos >= 0) {
                val end = body.indexOf(",photos:", pos)
                val segment = if (end >= 0 && end - pos < 20000) body.substring(pos, end) else ""
                val coords = Regex(
                    ",date:\"([^\"]+)\",type:\"[^\"]+\",latitude:(-?\\d+(?:\\.\\d+)?|null),longitude:(-?\\d+(?:\\.\\d+)?|null)",
                ).find(segment)
                if (coords != null) {
                    try {
                        val posted = LocalDateTime.parse(coords.groupValues[1]).atOffset(ZoneOffset.UTC)
                        item.posted = posted.toString()
                        if (coords.groupValues[2] != "null" && coords.groupValues[3] != "null" && settings.hasCoordinates) {
                            val lat = coords.groupValues[2].toDouble()
                            val lon = coords.groupValues[3].toDouble()
                            item.lat = lat
                            item.lon = lon
                            item.distanceMiles = HtmlUtil.haversineMiles(settings.lat, settings.lon, lat, lon)
                        }
                    } catch (_: Exception) {
                    }
                    break
                }
                pos = body.indexOf("post_id:$id,", pos + 1)
            }
            rows += item
        }
        return rows
    }

    fun collect(http: PoliteHttp, settings: AppSettings): Pair<List<Listing>, SourceResult> {
        val found = linkedMapOf<String, Listing>()
        val errors = mutableListOf<String>()
        var success = 0
        for (url in urls(settings.trashSlug())) {
            if ("trashnothing" in http.blocked) break
            try {
                val response = http.get("trashnothing", url)
                if (response.status != 200) throw SourceException("HTTP ${response.status} for $url")
                val rows = parse(response.body, url, settings)
                success += 1
                rows.forEach { found.putIfAbsent(it.key, it) }
            } catch (exc: Exception) {
                errors += exc.message ?: exc.toString()
            }
        }
        val status = when {
            errors.isEmpty() -> "ok"
            success > 0 -> "partial"
            else -> "failed"
        }
        return found.values.toList() to SourceResult(status, errors.joinToString(" | "), found.size)
    }
}
