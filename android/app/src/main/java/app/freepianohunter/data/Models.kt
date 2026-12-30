package app.freepianohunter.data

data class Listing(
    val source: String,
    val id: String,
    val key: String,
    var title: String,
    var description: String = "",
    var price: Double? = null,
    var priceLabel: String? = null,
    var freeConfirmed: Boolean = false,
    var location: String? = null,
    var lat: Double? = null,
    var lon: Double? = null,
    var distanceMiles: Double? = null,
    var posted: String? = null,
    var age: String? = null,
    var url: String = "",
    var category: String? = null,
    var imageUrls: MutableList<String> = mutableListOf(),
    var attributes: MutableList<String> = mutableListOf(),
    var status: String = "rejected",
    var score: Int = 0,
    var reasons: String = "",
    var model: String? = null,
    var keys: Int? = null,
    var action: String? = null,
    var notified: Boolean = false,
    var firstSeen: String? = null,
    var lastSeen: String? = null,
    var potential: Boolean = true,
)

data class SourceStatus(
    val name: String,
    val status: String,
    val detail: String,
    val checked: Int,
    val lastScan: String?,
)

data class ScanRun(
    val id: Long,
    val startedAt: String,
    val finishedAt: String,
    val trigger: String,
    val complete: Boolean,
    val summary: String,
)

data class Classification(
    val status: String,
    val score: Int,
    val reasons: List<String>,
    val model: String? = null,
    val keys: Int? = null,
    val action: String? = null,
    val freeConfirmed: Boolean = false,
)

data class ModelSpec(
    val brand: String,
    val model: String,
    val keys: Int,
    val action: String,
    val weighted: Boolean,
    val hammer: Boolean,
    val qualifies: Boolean,
    val aliases: List<String>,
) {
    val label: String get() = "$brand $model"
}

data class AppSettings(
    val zip: String = "",
    val radiusMiles: Double = 5.0,
    val citySlug: String = "",
    val offerupCity: String = "",
    val trashnothingGroup: String = "",
    val nextdoorCity: String = "",
    val facebookCity: String = "",
    val lat: Double = 0.0,
    val lon: Double = 0.0,
) {
    val hasZip: Boolean get() = zip.matches(Regex("\\d{5}(-\\d{4})?"))
    val hasCoordinates: Boolean get() = !(lat == 0.0 && lon == 0.0)
    fun offerupSlug(): String = offerupCity.ifBlank { citySlug }
    fun trashSlug(): String = trashnothingGroup.ifBlank { citySlug }
    fun nextdoorSlug(): String = nextdoorCity.ifBlank { citySlug }
}
