"""Score classified listings for free weighted 88-key digital pianos."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from free_piano_hunter.catalog import ModelSpec, find_model


DIGITAL_RE = re.compile(
    r"\b(digital|electric|electronic|clavinova|privia|celviano|stage piano|"
    r"weighted|hammer|ghs|gh3|ghc|rhc|pha-?4|pha-?50)\b",
    re.I,
)
ACOUSTIC_RE = re.compile(
    r"\b(acoustic|upright|baby grand|grand piano|player piano|spinet|console piano)\b",
    re.I,
)
KEYS_88_RE = re.compile(
    r"\b(88[\s-]?keys?|eighty[-\s]?eight|full[\s-]?size(?:d)?(?:\s+keys?)?|"
    r"full[\s-]?sized keyboard)\b",
    re.I,
)
SHORT_KEYS_RE = re.compile(
    r"\b((?:25|32|37|49|54|61|73|76)[\s-]?keys?|mini keys?|synth action)\b",
    re.I,
)
WEIGHTED_RE = re.compile(
    r"\b(weighted|hammer[\s-]?action|graded hammer|gha|progressive hammer|"
    r"rhc|rh3|pha-?4|pha-?50|ghs|gh3|ghc|scaled hammer|responsive hammer)\b",
    re.I,
)
UNWEIGHTED_RE = re.compile(
    r"\b(unweighted|non[-\s]?weighted|synth action|spring action|semi[-\s]?weighted|"
    r"not weighted|no weighted)\b",
    re.I,
)
ACCESSORY_RE = re.compile(
    r"\b(bench|stool|stand|cover|dust cover|pedal(?:s|board)?|sustain pedal|"
    r"case|bag|books?|method|lesson|sheet music|headphones?|adapter|power supply|"
    r"cable|midi cable)\b",
    re.I,
)
TOY_RE = re.compile(
    r"\b(toy(?:\s+piano|\s+keyboard)?|kids?(?:\s+piano|\s+keyboard)|"
    r"child(?:ren)?(?:'s)?\s+(?:piano|keyboard)|play(?:\s+|-)piano)\b",
    re.I,
)
INSTRUMENT_RE = re.compile(
    r"\b(piano|keyboard|key\s*board|clavinova|privia|synthesi[sz]er|synth)\b",
    re.I,
)
FREE_RE = re.compile(r"\bfree\b|\bgiving\s+(?:it\s+)?away\b|\bgiveaway\b|\bno charge\b", re.I)
FREE_NOISE_RE = re.compile(
    r"\bfree\s+(?:home\s+)?(?:delivery|shipping|tuning|lessons?|local pickup)\b",
    re.I,
)
PIANO_BRAND_RE = re.compile(
    r"\b(yamaha|casio|roland|korg|kawai|alesis|donner|kurzweil|nord|williams)\b",
    re.I,
)


@dataclass
class Classification:
    status: str
    score: int
    reasons: list[str] = field(default_factory=list)
    model: str | None = None
    keys: int | None = None
    action: str | None = None
    free_confirmed: bool = False
    llm_used: bool = False

    def as_dict(self) -> dict[str, Any]:
        return {
            "status": self.status,
            "score": self.score,
            "reasons": self.reasons,
            "model": self.model,
            "keys": self.keys,
            "action": self.action,
            "free_confirmed": self.free_confirmed,
            "llm_used": self.llm_used,
        }


def listing_text(item: dict[str, Any]) -> str:
    parts = [
        item.get("title") or "",
        item.get("description") or "",
        " ".join(item.get("attributes") or []),
        item.get("price_label") or "",
    ]
    return "\n".join(parts)


def confirm_free(item: dict[str, Any], text: str) -> bool:
    if item.get("category") == "zip" or item.get("free_confirmed") is True:
        return True
    price = item.get("price")
    if price == 0:
        return True
    cleaned = FREE_NOISE_RE.sub("", text)
    says_free = bool(FREE_RE.search(cleaned))
    if price in (1, None) and says_free:
        return True
    if price is None and item.get("source") in {
        "json",
        "email",
        "ksl",
        "facebook",
        "offerup",
        "trashnothing",
        "nextdoor",
    } and says_free:
        return True
    return False


def _key_count(text: str, spec: ModelSpec | None) -> int | None:
    if spec:
        return spec.keys
    if KEYS_88_RE.search(text):
        return 88
    match = SHORT_KEYS_RE.search(text)
    if match:
        digits = re.search(r"\d+", match.group(0))
        if digits:
            return int(digits.group(0))
    return None


def classify_listing(item: dict[str, Any], *, near_misses: bool = False) -> Classification:
    text = listing_text(item)
    reasons: list[str] = []
    score = 0
    spec = find_model(text)
    free = confirm_free(item, text)
    keys = _key_count(text, spec)
    digital = bool(DIGITAL_RE.search(text) or (spec and spec.qualifies))
    acoustic = bool(ACOUSTIC_RE.search(text))
    weighted = bool(WEIGHTED_RE.search(text) or (spec and (spec.weighted or spec.hammer)))
    unweighted = bool(UNWEIGHTED_RE.search(text) or (spec and not spec.weighted and not spec.hammer))
    instrument = bool(INSTRUMENT_RE.search(text) or spec or PIANO_BRAND_RE.search(text))
    accessory_hit = bool(ACCESSORY_RE.search(text))
    describes_playable = bool(spec or keys == 88 or weighted or digital or SHORT_KEYS_RE.search(text))
    accessory_only = accessory_hit and not describes_playable
    toy = bool(TOY_RE.search(text)) and not (spec and spec.qualifies) and keys != 88

    if toy:
        return Classification(
            status="rejected",
            score=-45,
            reasons=["Toy or children's keyboard."],
            free_confirmed=free,
        )

    if accessory_only:
        return Classification(
            status="rejected",
            score=-50,
            reasons=["Accessory listing without a playable piano or keyboard."],
            free_confirmed=free,
        )

    if not instrument and not spec:
        return Classification(
            status="rejected",
            score=-20,
            reasons=["Title and description do not look like a piano or keyboard."],
            free_confirmed=free,
        )

    score += 15
    reasons.append("Looks like a piano or keyboard listing.")

    if spec:
        score += 25
        reasons.append(f"Matched catalog model {spec.label} ({spec.keys} keys, {spec.action}).")
        if not spec.qualifies:
            return Classification(
                status="rejected",
                score=score - 40,
                reasons=reasons + [f"{spec.label} is not a weighted 88-key hammer-action piano."],
                model=spec.label,
                keys=spec.keys,
                action=spec.action,
                free_confirmed=free,
            )

    if acoustic and not digital:
        return Classification(
            status="rejected",
            score=score - 40,
            reasons=reasons + ["Acoustic upright or grand without electric/digital wording."],
            model=spec.label if spec else None,
            keys=keys,
            action=spec.action if spec else None,
            free_confirmed=free,
        )

    if keys is not None and keys < 88:
        return Classification(
            status="rejected",
            score=score - 35,
            reasons=reasons + [f"Only {keys} keys; need 88 or full-size."],
            model=spec.label if spec else None,
            keys=keys,
            action=spec.action if spec else None,
            free_confirmed=free,
        )

    if unweighted and not weighted:
        return Classification(
            status="rejected",
            score=score - 30,
            reasons=reasons + ["Unweighted, semi-weighted, or synth-action keys."],
            model=spec.label if spec else None,
            keys=keys,
            action=spec.action if spec else None,
            free_confirmed=free,
        )

    if digital:
        score += 15
        reasons.append("Described as digital, electric, or electronic.")
    if keys == 88:
        score += 20
        reasons.append("88-key or full-size keyboard.")
    if weighted:
        score += 20
        reasons.append("Weighted, hammer, graded hammer, GHA, or progressive hammer action.")

    if not free:
        price = item.get("price")
        if near_misses and (digital or weighted or (spec and spec.qualifies)):
            status = "near_miss"
            reasons.append("Paid or unconfirmed-price listing kept as a near miss.")
            return Classification(
                status=status,
                score=score,
                reasons=reasons,
                model=spec.label if spec else None,
                keys=keys,
                action=(spec.action if spec else ("weighted/hammer" if weighted else None)),
                free_confirmed=False,
            )
        return Classification(
            status="rejected",
            score=score - 40,
            reasons=reasons + ["Price is not confirmed free."],
            model=spec.label if spec else None,
            keys=keys,
            action=spec.action if spec else None,
            free_confirmed=False,
        )

    reasons.append("Price confirmed free.")
    score += 10

    qualifies_action = weighted or (spec.qualifies if spec else False)
    qualifies_keys = keys == 88 or (spec.keys == 88 if spec else False)
    if qualifies_keys and qualifies_action and (digital or (spec and spec.qualifies)):
        status = "match"
        reasons.append("Unattended match: free, 88 keys, and weighted or hammer action.")
    elif score >= 40:
        status = "possible"
        reasons.append("Free piano or keyboard, but key count or action still needs a look.")
    else:
        status = "possible"
        reasons.append("Free listing that might be relevant; details are thin.")

    return Classification(
        status=status,
        score=score,
        reasons=reasons,
        model=spec.label if spec else None,
        keys=keys,
        action=(spec.action if spec else ("weighted/hammer" if weighted else None)),
        free_confirmed=True,
    )


def apply_classification(item: dict[str, Any], result: Classification) -> dict[str, Any]:
    item["classification"] = result.as_dict()
    item["status"] = result.status
    item["score"] = result.score
    item["free_confirmed"] = result.free_confirmed
    item["review_hint"] = "; ".join(result.reasons)
    if result.model:
        item["matched_model"] = result.model
    return item
