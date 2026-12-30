package app.freepianohunter.scan

import app.freepianohunter.data.AppSettings
import app.freepianohunter.data.Listing
import app.freepianohunter.net.PoliteHttp
import app.freepianohunter.net.SourceException
import org.jsoup.Jsoup

object NextdoorSource {
    private val listingHref = Regex("/for_sale_and_free/([0-9a-fA-F-]{8,})")

    fun urls(citySlug: String): List<String> {
        val city = HtmlUtil.requireSlug(citySlug, "city slug")
        return listOf(
            "https://nextdoor.com/marketplace/$city/free/musical-instruments/",
            "https://nextdoor.com/marketplace/$city/free/",
        )
    }

    fun parse(body: String, url: String): List<Listing> {
        val soup = Jsoup.parse(body)
        val text = soup.text().lowercase()
        if ("log in" in text && "for_sale_and_free" !in body && "marketplace" !in text) {
            throw SourceException("Nextdoor requires login for this page. Open Marketplace in a browser.")
        }
        val anchors = soup.select("a[href]").filter { listingHref.containsMatchIn(it.attr("href")) }
        if (anchors.isEmpty()) {
            if ("marketplace" in text || "free" in text) return emptyList()
            throw SourceException("Nextdoor public listings could not be parsed: $url")
        }
        val rows = mutableListOf<Listing>()
        var parsedAny = false
        for (anchor in anchors) {
            val match = listingHref.find(anchor.attr("href")) ?: continue
            val spans = anchor.select("span").map { HtmlUtil.clean(it.text()) }.filter { it.isNotEmpty() }
            val idx = spans.indexOfFirst { it.startsWith("·") }
            if (idx < 2) continue
            parsedAny = true
            val title = spans[0]
            val priceText = spans[idx - 1]
            val location = spans[idx].trimStart('·').trim()
            val item = HtmlUtil.listing(
                "nextdoor",
                match.groupValues[1],
                title,
                HtmlUtil.numeric(priceText),
                location,
                "https://nextdoor.com/for_sale_and_free/${match.groupValues[1]}/",
            )
            val sold = Regex("sold|pending", RegexOption.IGNORE_CASE).containsMatchIn(priceText)
            item.freeConfirmed = item.price == 0.0 && !sold
            item.potential = !sold && (item.price in listOf(0.0, 1.0) || (item.price == null && HtmlUtil.saysFree(title)))
            if (item.price == 1.0) item.freeConfirmed = HtmlUtil.saysFree(title)
            item.imageUrls = anchor.select("img[src]").map { it.attr("src") }.take(2).toMutableList()
            rows += item
        }
        if (anchors.isNotEmpty() && !parsedAny) {
            throw SourceException("Nextdoor listing format changed: $url")
        }
        return rows
    }

    fun collect(http: PoliteHttp, settings: AppSettings): Pair<List<Listing>, SourceResult> {
        val found = linkedMapOf<String, Listing>()
        val errors = mutableListOf<String>()
        var success = 0
        for (url in urls(settings.nextdoorSlug())) {
            if ("nextdoor" in http.blocked) break
            try {
                val response = http.get("nextdoor", url)
                if ("/login" in response.url.lowercase() || "checkpoint" in response.url.lowercase()) {
                    throw SourceException("Nextdoor redirected to login. Open Marketplace in a browser.")
                }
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
