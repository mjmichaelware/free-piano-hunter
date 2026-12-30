package app.freepianohunter.scan

import app.freepianohunter.data.Listing
import com.google.gson.JsonArray
import com.google.gson.JsonElement
import com.google.gson.JsonObject

object HtmlUtil {
    private val freeNoise = Regex(
        "\\b(?:free\\s+(?:home\\s+)?(?:delivery|shipping|install(?:ation)?|tuning|lessons?)|hands.free)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val saysFree = Regex("\\bfree\\b|\\bgiveaway\\b|\\bgiving\\s+away\\b", RegexOption.IGNORE_CASE)
    val relevant = Regex(
        "piano|keyboard|key\\s*board|yamaha|casio|roland|korg|kawai|clavinova|privia|alesis|donner|weighted|hammer|\\bgha\\b|\\b88\\b|synth|synthesi[sz]er|\\bmidi\\b|musical|instrument|\\borgan\\b|kurzweil|nord\\b",
        RegexOption.IGNORE_CASE,
    )

    fun clean(text: String?): String = (text ?: "").replace(Regex("\\s+"), " ").trim()

    fun numeric(value: Any?): Double? {
        if (value == null) return null
        if (value is Number) return value.toDouble()
        val text = value.toString().trim()
        if (text.equals("free", ignoreCase = true)) return 0.0
        return text.replace("$", "").replace(",", "").toDoubleOrNull()
    }

    fun saysFree(text: String): Boolean = saysFree.containsMatchIn(freeNoise.replace(text, ""))

    fun listing(
        source: String,
        id: String,
        title: String,
        price: Double?,
        location: String?,
        url: String,
    ): Listing = Listing(
        source = source,
        id = id,
        key = "$source:$id",
        title = title,
        price = price,
        location = location,
        url = url,
    )

    fun requireSlug(value: String, label: String): String {
        val slug = value.trim().trim('/')
        if (slug.isEmpty()) throw SourceConfigException("Set $label in Settings before scanning this source.")
        if (!slug.matches(Regex("[A-Za-z0-9][A-Za-z0-9._-]{0,80}"))) {
            throw SourceConfigException("$label must be a city or group slug, not a full URL.")
        }
        return slug
    }

    fun walk(element: JsonElement): Sequence<JsonObject> = sequence {
        when {
            element.isJsonObject -> {
                val obj = element.asJsonObject
                yield(obj)
                for ((_, value) in obj.entrySet()) yieldAll(walk(value))
            }
            element.isJsonArray -> {
                val array: JsonArray = element.asJsonArray
                for (value in array) yieldAll(walk(value))
            }
        }
    }

    fun haversineMiles(lat1: Double, lon1: Double, lat2: Double, lon2: Double): Double {
        val a1 = Math.toRadians(lat1)
        val o1 = Math.toRadians(lon1)
        val a2 = Math.toRadians(lat2)
        val o2 = Math.toRadians(lon2)
        val h = Math.sin((a2 - a1) / 2).let { it * it } +
            Math.cos(a1) * Math.cos(a2) * Math.sin((o2 - o1) / 2).let { it * it }
        val miles = 3958.8 * 2 * Math.asin(Math.min(1.0, Math.sqrt(h)))
        return Math.round(miles * 100.0) / 100.0
    }
}

class SourceConfigException(message: String) : Exception(message)
