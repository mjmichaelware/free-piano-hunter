package app.freepianohunter.classify

import app.freepianohunter.data.Classification
import app.freepianohunter.data.Listing
import app.freepianohunter.data.ModelSpec

object Classifier {
    private val digital = Regex(
        "\\b(digital|electric|electronic|clavinova|privia|celviano|stage piano|weighted|hammer|ghs|gh3|ghc|rhc|pha-?4|pha-?50)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val acoustic = Regex(
        "\\b(acoustic|upright|baby grand|grand piano|player piano|spinet|console piano)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val keys88 = Regex(
        "\\b(88[\\s-]?keys?|eighty[-\\s]?eight|full[\\s-]?size(?:d)?(?:\\s+keys?)?|full[\\s-]?sized keyboard)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val shortKeys = Regex(
        "\\b((?:25|32|37|49|54|61|73|76)[\\s-]?keys?|mini keys?|synth action)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val weighted = Regex(
        "\\b(weighted|hammer[\\s-]?action|graded hammer|gha|progressive hammer|rhc|rh3|pha-?4|pha-?50|ghs|gh3|ghc|scaled hammer|responsive hammer)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val unweighted = Regex(
        "\\b(unweighted|non[-\\s]?weighted|synth action|spring action|semi[-\\s]?weighted|not weighted|no weighted)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val accessory = Regex(
        "\\b(bench|stool|stand|cover|dust cover|pedal(?:s|board)?|sustain pedal|case|bag|books?|method|lesson|sheet music|headphones?|adapter|power supply|cable|midi cable)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val toy = Regex(
        "\\b(toy(?:\\s+piano|\\s+keyboard)?|kids?(?:\\s+piano|\\s+keyboard)|child(?:ren)?(?:'s)?\\s+(?:piano|keyboard)|play(?:\\s+|-)piano)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val instrument = Regex(
        "\\b(piano|keyboard|key\\s*board|clavinova|privia|synthesi[sz]er|synth)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val brand = Regex(
        "\\b(yamaha|casio|roland|korg|kawai|alesis|donner|kurzweil|nord|williams)\\b",
        RegexOption.IGNORE_CASE,
    )
    private val free = Regex("\\bfree\\b|\\bgiving\\s+(?:it\\s+)?away\\b|\\bgiveaway\\b|\\bno charge\\b", RegexOption.IGNORE_CASE)
    private val freeNoise = Regex("\\bfree\\s+(?:home\\s+)?(?:delivery|shipping|tuning|lessons?|local pickup)\\b", RegexOption.IGNORE_CASE)

    fun listingText(item: Listing): String =
        listOf(item.title, item.description, item.attributes.joinToString(" "), item.priceLabel ?: "").joinToString("\n")

    fun confirmFree(item: Listing, text: String): Boolean {
        if (item.category == "zip" || item.freeConfirmed) return true
        if (item.price == 0.0) return true
        val saysFree = free.containsMatchIn(freeNoise.replace(text, ""))
        if (item.price in listOf(1.0, null) && saysFree) return true
        if (item.price == null && item.source in setOf("offerup", "trashnothing", "nextdoor") && saysFree) return true
        return false
    }

    private fun keyCount(text: String, spec: ModelSpec?): Int? {
        if (spec != null) return spec.keys
        if (keys88.containsMatchIn(text)) return 88
        val match = shortKeys.find(text) ?: return null
        return Regex("\\d+").find(match.value)?.value?.toIntOrNull()
    }

    fun classify(item: Listing, specs: List<ModelSpec>): Classification {
        val text = listingText(item)
        val reasons = mutableListOf<String>()
        var score = 0
        val spec = Catalog.findModel(text, specs)
        val isFree = confirmFree(item, text)
        val keys = keyCount(text, spec)
        val isDigital = digital.containsMatchIn(text) || (spec?.qualifies == true)
        val isAcoustic = acoustic.containsMatchIn(text)
        val isWeighted = weighted.containsMatchIn(text) || (spec != null && (spec.weighted || spec.hammer))
        val isUnweighted = unweighted.containsMatchIn(text) || (spec != null && !spec.weighted && !spec.hammer)
        val isInstrument = instrument.containsMatchIn(text) || spec != null || brand.containsMatchIn(text)
        val accessoryHit = accessory.containsMatchIn(text)
        val playable = spec != null || keys == 88 || isWeighted || isDigital || shortKeys.containsMatchIn(text)
        val accessoryOnly = accessoryHit && !playable
        val isToy = toy.containsMatchIn(text) && spec?.qualifies != true && keys != 88

        if (isToy) {
            return Classification("rejected", -45, listOf("Toy or children's keyboard."), freeConfirmed = isFree)
        }
        if (accessoryOnly) {
            return Classification("rejected", -50, listOf("Accessory listing without a playable piano or keyboard."), freeConfirmed = isFree)
        }
        if (!isInstrument && spec == null) {
            return Classification("rejected", -20, listOf("Title and description do not look like a piano or keyboard."), freeConfirmed = isFree)
        }

        score += 15
        reasons += "Looks like a piano or keyboard listing."
        if (spec != null) {
            score += 25
            reasons += "Matched catalog model ${spec.label} (${spec.keys} keys, ${spec.action})."
            if (!spec.qualifies) {
                return Classification(
                    "rejected",
                    score - 40,
                    reasons + "${spec.label} is not a weighted 88-key hammer-action piano.",
                    spec.label,
                    spec.keys,
                    spec.action,
                    isFree,
                )
            }
        }
        if (isAcoustic && !isDigital) {
            return Classification(
                "rejected",
                score - 40,
                reasons + "Acoustic upright or grand without electric/digital wording.",
                spec?.label,
                keys,
                spec?.action,
                isFree,
            )
        }
        if (keys != null && keys < 88) {
            return Classification(
                "rejected",
                score - 35,
                reasons + "Only $keys keys; need 88 or full-size.",
                spec?.label,
                keys,
                spec?.action,
                isFree,
            )
        }
        if (isUnweighted && !isWeighted) {
            return Classification(
                "rejected",
                score - 30,
                reasons + "Unweighted, semi-weighted, or synth-action keys.",
                spec?.label,
                keys,
                spec?.action,
                isFree,
            )
        }
        if (isDigital) {
            score += 15
            reasons += "Described as digital, electric, or electronic."
        }
        if (keys == 88) {
            score += 20
            reasons += "88-key or full-size keyboard."
        }
        if (isWeighted) {
            score += 20
            reasons += "Weighted, hammer, graded hammer, GHA, or progressive hammer action."
        }
        if (!isFree) {
            return Classification(
                "rejected",
                score - 40,
                reasons + "Price is not confirmed free.",
                spec?.label,
                keys,
                spec?.action,
                false,
            )
        }
        reasons += "Price confirmed free."
        score += 10
        val qualifiesAction = isWeighted || spec?.qualifies == true
        val qualifiesKeys = keys == 88 || spec?.keys == 88
        val status: String
        if (qualifiesKeys && qualifiesAction && (isDigital || spec?.qualifies == true)) {
            status = "match"
            reasons += "Unattended match: free, 88 keys, and weighted or hammer action."
        } else if (score >= 40) {
            status = "possible"
            reasons += "Free piano or keyboard, but key count or action still needs a look."
        } else {
            status = "possible"
            reasons += "Free listing that might be relevant; details are thin."
        }
        return Classification(
            status,
            score,
            reasons,
            spec?.label,
            keys,
            spec?.action ?: if (isWeighted) "weighted/hammer" else null,
            true,
        )
    }

    fun apply(item: Listing, result: Classification) {
        item.status = result.status
        item.score = result.score
        item.reasons = result.reasons.joinToString("; ")
        item.model = result.model
        item.keys = result.keys
        item.action = result.action
        item.freeConfirmed = result.freeConfirmed
    }
}
