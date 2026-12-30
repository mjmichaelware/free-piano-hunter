package app.freepianohunter

import app.freepianohunter.classify.Catalog
import app.freepianohunter.classify.Classifier
import app.freepianohunter.data.Listing
import org.junit.Assert.assertEquals
import org.junit.Test

class ClassifierTest {
    private val specs = Catalog.loadFromJson(
        javaClass.classLoader!!.getResource("models.json")?.readText()
            ?: java.io.File("src/main/assets/models.json").readText(),
    )

    private fun listing(title: String, description: String = "", price: Double? = 0.0) = Listing(
        source = "craigslist",
        id = "1",
        key = "craigslist:1",
        title = title,
        description = description,
        price = price,
        category = "zip",
        freeConfirmed = price == 0.0,
    )

    @Test
    fun catalogMatchYamahaP125() {
        val result = Classifier.classify(listing("Yamaha P-125 digital piano", "88 keys, graded hammer, free"), specs)
        assertEquals("match", result.status)
        assertEquals("Yamaha P-125", result.model)
        assertEquals(88, result.keys)
    }

    @Test
    fun rejectsAcousticUpright() {
        val result = Classifier.classify(listing("Free upright piano", "Acoustic console, needs tuning"), specs)
        assertEquals("rejected", result.status)
    }

    @Test
    fun rejectsShortKeyboard() {
        val result = Classifier.classify(listing("Casio CT-S1 keyboard", "61 keys, free"), specs)
        assertEquals("rejected", result.status)
    }

    @Test
    fun rejectsToyKeyboard() {
        val result = Classifier.classify(listing("Free toy keyboard", "Kids piano with mini keys"), specs)
        assertEquals("rejected", result.status)
    }

    @Test
    fun rejectsAccessory() {
        val result = Classifier.classify(listing("Piano bench free", "Adjustable bench only"), specs)
        assertEquals("rejected", result.status)
    }

    @Test
    fun possibleWhenDetailsThin() {
        val result = Classifier.classify(listing("Free digital piano", "Works, pickup today"), specs)
        assertEquals("possible", result.status)
    }
}
