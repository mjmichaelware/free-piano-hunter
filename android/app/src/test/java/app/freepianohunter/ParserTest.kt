package app.freepianohunter

import app.freepianohunter.classify.Catalog
import app.freepianohunter.classify.Classifier
import app.freepianohunter.data.AppSettings
import app.freepianohunter.scan.CraigslistSource
import app.freepianohunter.scan.NextdoorSource
import app.freepianohunter.scan.OfferUpSource
import app.freepianohunter.scan.TrashNothingSource
import com.google.gson.JsonParser
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ParserTest {
    private val settings = AppSettings(zip = "12345", radiusMiles = 5.0, citySlug = "example-city-st", lat = 40.0, lon = -100.0)
    private val specs = Catalog.loadFromJson(java.io.File("src/main/assets/models.json").readText())

    private fun resource(name: String): String =
        javaClass.classLoader!!.getResource(name)!!.readText()

    @Test
    fun craigslistSearchUrlUsesConfiguredZip() {
        val url = CraigslistSource.searchUrl("zip", "12345", "piano", 5.0, null)
        assertTrue(url.contains("postal=12345"))
        assertTrue(url.contains("search_distance=5"))
    }

    @Test
    fun decodeCraigslistFixture() {
        val payload = JsonParser.parseString(resource("craigslist_search.json")).asJsonObject
        val rows = CraigslistSource.decode(payload, "zip", settings)
        assertEquals(1, rows.size)
        assertTrue(rows[0].title.startsWith("Yamaha P-125"))
        assertTrue(rows[0].freeConfirmed)
        assertEquals(0.0, rows[0].distanceMiles)
        val scored = Classifier.classify(rows[0], specs)
        assertEquals("match", scored.status)
    }

    @Test
    fun parseOfferUpFixture() {
        val rows = OfferUpSource.parse(resource("offerup_search.html"), "https://offerup.com/c/musical-instruments/in/example-city-st")
        val piano = rows.first { it.id == "111" }
        assertTrue(piano.freeConfirmed)
        assertEquals("match", Classifier.classify(piano, specs).status)
    }

    @Test
    fun parseTrashNothingFixture() {
        val rows = TrashNothingSource.parse(
            resource("trashnothing_browse.html"),
            "https://trashnothing.com/example-freecycle/browse",
            settings,
        )
        assertEquals(1, rows.size)
        assertEquals(0.0, rows[0].distanceMiles)
        assertEquals("match", Classifier.classify(rows[0], specs).status)
    }

    @Test
    fun parseNextdoorFixture() {
        val rows = NextdoorSource.parse(resource("nextdoor_free.html"), "https://nextdoor.com/marketplace/example-city--st/free/")
        val piano = rows.first { it.title.contains("FP-10") }
        assertTrue(piano.freeConfirmed)
        assertEquals("match", Classifier.classify(piano, specs).status)
    }

    @Test
    fun sourceUrlsUseCitySlug() {
        assertTrue(OfferUpSource.urls("example-city-st").all { it.contains("/in/example-city-st") })
        assertTrue(TrashNothingSource.urls("example-freecycle")[0].contains("/example-freecycle/browse"))
        assertTrue(NextdoorSource.urls("example-city--st")[0].contains("/example-city--st/"))
    }
}
