package app.freepianohunter.scan

import app.freepianohunter.data.AppSettings
import app.freepianohunter.data.Listing
import app.freepianohunter.net.PoliteHttp
import app.freepianohunter.net.SourceException
import com.google.gson.JsonParser
import org.jsoup.Jsoup

object OfferUpSource {
    fun urls(citySlug: String): List<String> {
        val city = HtmlUtil.requireSlug(citySlug, "city slug")
        return listOf(
            "https://offerup.com/c/musical-instruments/music-keyboard/in/$city",
            "https://offerup.com/c/musical-instruments/in/$city",
            "https://offerup.com/t/free/in/$city",
        )
    }

    fun parse(body: String, url: String): List<Listing> {
        val soup = Jsoup.parse(body)
        val tag = soup.getElementById("__NEXT_DATA__") ?: throw SourceException("OfferUp listing data not found: $url")
        val data = try {
            JsonParser.parseString(tag.data().ifBlank { tag.html() })
        } catch (exc: Exception) {
            throw SourceException("OfferUp listing data was not valid JSON: $url")
        }
        val rows = mutableListOf<Listing>()
        for (obj in HtmlUtil.walk(data)) {
            if (obj.get("__typename")?.asString != "ModularFeedListing") continue
            val id = obj.get("listingId")?.asString
            val title = obj.get("title")?.asString
            if (id.isNullOrBlank() || title.isNullOrBlank()) {
                throw SourceException("OfferUp listing is missing its id or title")
            }
            val price = HtmlUtil.numeric(obj.get("price")?.let { if (it.isJsonNull) null else it.asString })
            val item = HtmlUtil.listing(
                "offerup",
                id,
                title,
                price,
                obj.get("locationName")?.asString,
                "https://offerup.com/item/detail/$id",
            )
            val freeWording = HtmlUtil.saysFree(title)
            item.freeConfirmed = price == 0.0 || (price in listOf(1.0, null) && freeWording)
            item.potential = price in listOf(0.0, 1.0, null) || freeWording
            val image = obj.getAsJsonObject("image")
            val imageUrl = image?.get("url")?.asString
            if (!imageUrl.isNullOrBlank()) item.imageUrls = mutableListOf(imageUrl)
            rows += item
        }
        return rows
    }

    fun collect(http: PoliteHttp, settings: AppSettings): Pair<List<Listing>, SourceResult> {
        val found = linkedMapOf<String, Listing>()
        val errors = mutableListOf<String>()
        var success = 0
        for (url in urls(settings.offerupSlug())) {
            if ("offerup" in http.blocked) break
            try {
                val response = http.get("offerup", url)
                if (response.status != 200) throw SourceException("HTTP ${response.status} for $url")
                val rows = parse(response.body, url)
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
