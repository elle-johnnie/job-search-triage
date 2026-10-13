from jobtriage.dedup import listing_key, normalize_company, normalize_title


def test_company_suffixes_and_punctuation():
    assert normalize_company("Acme Robotics, Inc.") == normalize_company("acme robotics")


def test_title_strips_req_ids_and_location_noise():
    a = normalize_title("Software Engineer, Simulation - JR-202621403 (Evergreen) (Open)")
    b = normalize_title("Software Engineer, Simulation")
    assert a == b


def test_senior_abbreviation():
    assert normalize_title("Sr. Backend Engineer") == normalize_title("Senior Backend Engineer")


def test_distinct_roles_stay_distinct():
    assert listing_key("Acme", "Software Engineer II") != listing_key("Acme", "Senior Software Engineer")
