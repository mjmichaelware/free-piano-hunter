from free_piano_hunter.geo import haversine_miles, in_radius


def test_zero_distance():
    assert haversine_miles(40.0, -100.0, 40.0, -100.0) == 0


def test_known_span():
    # About 69 miles per degree of latitude.
    miles = haversine_miles(40.0, -100.0, 41.0, -100.0)
    assert 68 < miles < 70


def test_unknown_distance_stays_in_radius():
    assert in_radius(None, 5) is True
    assert in_radius(5.0, 5) is True
    assert in_radius(5.1, 5) is False
