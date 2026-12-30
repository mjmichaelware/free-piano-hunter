package app.freepianohunter.data

import android.content.Context

class SettingsStore(context: Context) {
    private val prefs = context.getSharedPreferences("hunter_settings", Context.MODE_PRIVATE)

    fun load(): AppSettings = AppSettings(
        zip = prefs.getString("zip", "") ?: "",
        radiusMiles = prefs.getFloat("radius", 5f).toDouble(),
        citySlug = prefs.getString("city_slug", "") ?: "",
        offerupCity = prefs.getString("offerup_city", "") ?: "",
        trashnothingGroup = prefs.getString("trash_group", "") ?: "",
        nextdoorCity = prefs.getString("nextdoor_city", "") ?: "",
        facebookCity = prefs.getString("facebook_city", "") ?: "",
        lat = prefs.getFloat("lat", 0f).toDouble(),
        lon = prefs.getFloat("lon", 0f).toDouble(),
    )

    fun save(settings: AppSettings) {
        prefs.edit()
            .putString("zip", settings.zip.trim())
            .putFloat("radius", settings.radiusMiles.toFloat())
            .putString("city_slug", settings.citySlug.trim())
            .putString("offerup_city", settings.offerupCity.trim())
            .putString("trash_group", settings.trashnothingGroup.trim())
            .putString("nextdoor_city", settings.nextdoorCity.trim())
            .putString("facebook_city", settings.facebookCity.trim())
            .putFloat("lat", settings.lat.toFloat())
            .putFloat("lon", settings.lon.toFloat())
            .apply()
    }

    fun saveCoordinates(lat: Double, lon: Double) {
        prefs.edit().putFloat("lat", lat.toFloat()).putFloat("lon", lon.toFloat()).apply()
    }
}
