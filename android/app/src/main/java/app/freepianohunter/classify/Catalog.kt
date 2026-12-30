package app.freepianohunter.classify

import android.content.Context
import app.freepianohunter.data.ModelSpec
import com.google.gson.JsonParser

object Catalog {
    @Volatile
    private var cached: List<ModelSpec>? = null

    fun load(context: Context): List<ModelSpec> {
        cached?.let { return it }
        val text = context.assets.open("models.json").bufferedReader().use { it.readText() }
        return loadFromJson(text).also { cached = it }
    }

    fun loadFromJson(text: String): List<ModelSpec> {
        val root = JsonParser.parseString(text).asJsonObject
        val specs = mutableListOf<ModelSpec>()
        for (row in root.getAsJsonArray("models")) {
            val obj = row.asJsonObject
            val aliases = obj.getAsJsonArray("aliases")?.map { it.asString } ?: emptyList()
            specs.add(
                ModelSpec(
                    brand = obj.get("brand").asString,
                    model = obj.get("model").asString,
                    keys = obj.get("keys").asInt,
                    action = obj.get("action").asString,
                    weighted = obj.get("weighted").asBoolean,
                    hammer = obj.get("hammer").asBoolean,
                    qualifies = obj.get("qualifies").asBoolean,
                    aliases = aliases,
                ),
            )
        }
        return specs.sortedByDescending { spec -> spec.aliases.maxOfOrNull { normalize(it).length } ?: 0 }
    }

    fun findModel(text: String, specs: List<ModelSpec>): ModelSpec? {
        val haystack = normalize(text)
        if (haystack.isEmpty()) return null
        val lowered = text.lowercase()
        for (spec in specs) {
            val candidates = spec.aliases + spec.model + "${spec.brand} ${spec.model}"
            for (alias in candidates) {
                val compact = normalize(alias)
                if (compact.length < 3) continue
                if (compact in haystack) return spec
                if (Regex("\\b${Regex.escape(alias.lowercase())}\\b").containsMatchIn(lowered)) return spec
            }
        }
        return null
    }

    fun normalize(text: String): String = text.lowercase().replace(Regex("[^a-z0-9]+"), "")
}
