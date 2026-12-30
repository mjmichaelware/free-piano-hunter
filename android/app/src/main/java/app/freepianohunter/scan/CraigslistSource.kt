package app.freepianohunter.scan

import app.freepianohunter.data.AppSettings
import app.freepianohunter.data.Listing
import app.freepianohunter.net.PoliteHttp
import app.freepianohunter.net.SourceException
import com.google.gson.JsonArray
import com.google.gson.JsonObject
import com.google.gson.JsonParser
import org.jsoup.Jsoup
import java.net.URLEncoder
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

object CraigslistSource {
    private const val API = "https://sapi.craigslist.org/web/v8/postings/search/full"

    fun searchUrl(category: String, postal: String, query: String?, radius: Double, maxPrice: Int?): String {
        val params = mutableListOf("searchPath=$category")
        if (!query.isNullOrBlank()) params += "query=" + URLEncoder.encode(query, "UTF-8")
        val radiusText = if (radius % 1.0 == 0.0) radius.toInt().toString() else radius.toString()
        params += listOf(
            "sort=date",
            "batch=1-0-360-1-0",
            "lang=en",
            "cc=us",
            "postal=$postal",
            "search_distance=$radiusText",
        )
        if (maxPrice != null) params += "max_price=$maxPrice"
        return API + "?" + params.joinToString("&")
    }

    fun decode(payload: JsonObject, category: String, settings: AppSettings): List<Listing> {
        val data = payload.getAsJsonObject("data") ?: throw SourceException("Craigslist response has no data object")
        if (payload.has("errors") && !payload.get("errors").isJsonNull) {
            val errors = payload.get("errors")
            if (errors.isJsonArray && errors.asJsonArray.size() > 0 || errors.isJsonObject) {
                throw SourceException("Craigslist errors: ${errors.toString().take(500)}")
            }
        }
        val params = mutableMapOf<String, String>()
        data.getAsJsonArray("humanReadableParams")?.forEach { el ->
            if (el.isJsonObject) {
                val obj = el.asJsonObject
                params[obj.get("key")?.asString ?: ""] = obj.get("value")?.asString ?: ""
            }
        }
        if (params["postal"] != null && params["postal"] != settings.zip) {
            throw SourceException("Craigslist did not confirm postal code ${settings.zip}")
        }
        if (data.has("categoryAbbr") && data.get("categoryAbbr").asString != category) {
            throw SourceException("Unexpected Craigslist category")
        }
        val items = data.getAsJsonArray("items") ?: throw SourceException("Craigslist response has no items array")
        if (items.size() == 0) return emptyList()
        val decode = data.getAsJsonObject("decode") ?: throw SourceException("Craigslist decoding information is missing")
        if (!decode.has("minPostingId") || !decode.has("minPostedDate")) {
            throw SourceException("Craigslist decoding information is missing")
        }
        val minId = decode.get("minPostingId").asLong
        val minDate = decode.get("minPostedDate").asLong
        val locations = decode.getAsJsonArray("locationDescriptions")
        val out = mutableListOf<Listing>()
        for (raw in items) {
            if (!raw.isJsonArray || raw.asJsonArray.size() < 6) {
                throw SourceException("Could not decode Craigslist item; the response format may have changed")
            }
            val it = raw.asJsonArray
            val tags = mutableMapOf<Int, JsonArray>()
            var title: String? = null
            for (i in 5 until it.size()) {
                val extra = it[i]
                if (extra.isJsonArray && extra.asJsonArray.size() > 0) {
                    tags[extra.asJsonArray[0].asInt] = extra.asJsonArray
                } else if (extra.isJsonPrimitive && extra.asJsonPrimitive.isString) {
                    title = extra.asString
                }
            }
            val slug = tags[6]?.takeIf { it.size() > 1 }?.get(1)?.asString ?: ""
            val key = tags[13]?.takeIf { it.size() > 1 }?.get(1)?.asString ?: ""
            if (title.isNullOrBlank() || key.isBlank()) {
                throw SourceException("Could not decode Craigslist item; missing title or listing key")
            }
            var location: String? = null
            var lat: Double? = null
            var lon: Double? = null
            var dist: Double? = null
            val rawLoc = if (it[4].isJsonPrimitive) it[4].asString else ""
            val parts = rawLoc.split("~")
            val ids = parts[0].split(":")
            try {
                val idx = if (ids.size > 1) ids[1].toInt() else ids[0].toInt()
                if (locations != null && idx in 0 until locations.size()) {
                    location = locations[idx].asString.ifBlank { null }
                }
            } catch (_: Exception) {
            }
            if (parts.size >= 3) {
                lat = parts[1].toDoubleOrNull()
                lon = parts[2].toDoubleOrNull()
                if (lat != null && lon != null && settings.hasCoordinates) {
                    dist = HtmlUtil.haversineMiles(settings.lat, settings.lon, lat, lon)
                }
            }
            val rawPrice = if (it[3].isJsonPrimitive && it[3].asJsonPrimitive.isNumber) it[3].asDouble else null
            val label = tags[10]?.takeIf { arr -> arr.size() > 1 }?.get(1)?.asString
            val price: Double?
            val free: Boolean
            if (category == "zip" || label?.trim()?.equals("free", true) == true) {
                price = 0.0
                free = true
            } else if (rawPrice != null && rawPrice >= 0) {
                price = rawPrice
                free = rawPrice == 0.0
            } else {
                price = null
                free = false
            }
            val postedEpoch = minDate + it[1].asLong
            val posted = Instant.ofEpochSecond(postedEpoch).atZone(ZoneId.systemDefault())
                .format(DateTimeFormatter.ISO_OFFSET_DATE_TIME)
            val images = mutableListOf<String>()
            tags[4]?.let { arr ->
                for (i in 1 until arr.size()) {
                    if (images.size >= 2) break
                    val im = arr[i].asString
                    if (":" in im) images += "https://images.craigslist.org/" + im.substringAfter(":") + "_600x450.jpg"
                }
            }
            val listingId = (minId + it[0].asLong).toString()
            val url = if (slug.isNotBlank()) {
                "https://www.craigslist.org/view/d/$slug/$key"
            } else {
                "https://www.craigslist.org/view/d/$key"
            }
            out += Listing(
                source = "craigslist",
                id = listingId,
                key = "craigslist:$listingId",
                title = title,
                price = price,
                priceLabel = label,
                freeConfirmed = free,
                location = location,
                lat = lat,
                lon = lon,
                distanceMiles = dist,
                posted = posted,
                age = ageLabel(postedEpoch),
                url = url,
                category = category,
                imageUrls = images,
            )
        }
        return out
    }

    fun collect(http: PoliteHttp, settings: AppSettings, terms: List<String>): Pair<List<Listing>, SourceResult> {
        val query = terms.joinToString("|")
        val radius = settings.radiusMiles
        val searches = listOf(
            Triple("zip", query, null as Int?),
            Triple("msa", query, 1),
            Triple("sss", query, 1),
            Triple("zip", null, null),
        )
        val found = linkedMapOf<String, Listing>()
        val errors = mutableListOf<String>()
        var success = 0
        for ((category, q, maxPrice) in searches) {
            if ("craigslist" in http.blocked) break
            try {
                val url = searchUrl(category, settings.zip, q, radius, maxPrice)
                val response = http.get("craigslist", url, mapOf("Referer" to "https://www.craigslist.org/"))
                if (response.status != 200) throw SourceException("HTTP ${response.status} for $url")
                val payload = JsonParser.parseString(response.body).asJsonObject
                val rows = decode(payload, category, settings)
                success += 1
                for (row in rows) {
                    if (q == null && !HtmlUtil.relevant.containsMatchIn(row.title)) continue
                    found.putIfAbsent(row.key, row)
                }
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

    fun fetchDetail(http: PoliteHttp, item: Listing) {
        val response = http.get("craigslist", item.url, mapOf("Referer" to "https://www.craigslist.org/"))
        if (response.status in listOf(404, 410)) return
        val soup = Jsoup.parse(response.body)
        val body = soup.selectFirst("#postingbody")
        val description = if (body != null) {
            body.select(".print-information").remove()
            body.text()
        } else {
            soup.select("script[type=application/ld+json]").firstNotNullOfOrNull { script ->
                try {
                    val obj = JsonParser.parseString(script.data()).asJsonObject
                    if (obj.get("@type")?.asString == "Product") obj.get("description")?.asString else null
                } catch (_: Exception) {
                    null
                }
            } ?: ""
        }
        if (description.isNotBlank()) item.description = description
        item.attributes = soup.select(".attrgroup span, .attrgroup .attr").map { it.text() }.toMutableList()
        val text = item.title + "\n" + item.description
        val saysFree = HtmlUtil.saysFree(text)
        item.freeConfirmed = item.category == "zip" || item.price == 0.0 || (item.price in listOf(1.0, null) && saysFree)
    }

    private fun ageLabel(epochSeconds: Long): String {
        val hours = ((System.currentTimeMillis() / 1000) - epochSeconds).coerceAtLeast(0) / 3600.0
        return when {
            hours < 1 -> "${(hours * 60).toInt()} minutes ago"
            hours < 48 -> "${hours.toInt()} hours ago"
            else -> "${(hours / 24).toInt()} days ago"
        }
    }
}

data class SourceResult(val status: String, val detail: String, val checked: Int)
