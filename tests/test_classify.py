from free_piano_hunter.classify import classify_listing


def test_catalog_match_yamaha_p125():
    result = classify_listing(
        {
            "title": "Yamaha P-125 digital piano",
            "description": "88 keys, graded hammer, free",
            "price": 0,
            "category": "zip",
        }
    )
    assert result.status == "match"
    assert result.model == "Yamaha P-125"
    assert result.keys == 88


def test_rejects_acoustic_upright():
    result = classify_listing(
        {
            "title": "Free upright piano",
            "description": "Acoustic console, needs tuning",
            "price": 0,
            "category": "zip",
        }
    )
    assert result.status == "rejected"
    assert any("Acoustic" in r for r in result.reasons)


def test_rejects_short_keyboard():
    result = classify_listing(
        {
            "title": "Casio CT-S1 keyboard",
            "description": "61 keys, free",
            "price": 0,
            "category": "zip",
        }
    )
    assert result.status == "rejected"


def test_rejects_unweighted_alesis_recital():
    result = classify_listing(
        {
            "title": "Alesis Recital 88 key",
            "description": "semi-weighted, free",
            "price": 0,
            "category": "zip",
        }
    )
    assert result.status == "rejected"


def test_rejects_accessory():
    result = classify_listing(
        {
            "title": "Piano bench free",
            "description": "Adjustable bench only",
            "price": 0,
            "category": "zip",
        }
    )
    assert result.status == "rejected"


def test_possible_when_details_thin():
    result = classify_listing(
        {
            "title": "Free digital piano",
            "description": "Works, pickup today",
            "price": 0,
            "category": "zip",
        }
    )
    assert result.status == "possible"


def test_near_miss_paid_weighted():
    result = classify_listing(
        {
            "title": "Roland FP-30X",
            "description": "88 keys PHA-4",
            "price": 400,
            "category": "msa",
        },
        near_misses=True,
    )
    assert result.status == "near_miss"


def test_electric_wording_allows_digital_console():
    result = classify_listing(
        {
            "title": "Free digital upright piano",
            "description": "Yamaha Clavinova, 88 keys, weighted hammer action",
            "price": 0,
            "category": "zip",
        }
    )
    assert result.status == "match"
