from athar_quotes.domain.grades import GradeRecord, GradeStatus, lookup_grade


def test_lookup_grade_ungraded_is_no_grade_recorded():
    grades = {
        "bukhari:1": [
            GradeRecord("bukhari:1", raw_grade=None, grade_summary=None, grader="multiple")
        ]
    }
    r = lookup_grade(grades, "bukhari:1")
    assert r.status is GradeStatus.NO_GRADE_RECORDED
    assert r.records == ()


def test_lookup_grade_ahmad_missing_is_no_grade_recorded():
    r = lookup_grade({}, "ahmad:59")
    assert r.status is GradeStatus.NO_GRADE_RECORDED


def test_lookup_grade_recorded_when_raw_present():
    grades = {
        "abudawud:1": [
            GradeRecord("abudawud:1", raw_grade="Sahih", grade_summary="Sahih", grader="Al-Albani")
        ]
    }
    r = lookup_grade(grades, "abudawud:1")
    assert r.status is GradeStatus.RECORDED
    assert r.records[0].raw_grade == "Sahih"


def test_lookup_grade_ignores_empty_raw_even_with_normalized():
    # bukhari/muslim style rows: normalized_grade exists but raw_grade is empty.
    grades = {
        "muslim:1": [GradeRecord("muslim:1", raw_grade="", grade_summary="", grader="multiple")]
    }
    r = lookup_grade(grades, "muslim:1")
    assert r.status is GradeStatus.NO_GRADE_RECORDED


def test_lookup_grade_whitespace_raw_is_no_grade_recorded():
    grades = {"bukhari:2": [GradeRecord("bukhari:2", raw_grade="   ", grader="multiple")]}
    r = lookup_grade(grades, "bukhari:2")
    assert r.status is GradeStatus.NO_GRADE_RECORDED


def test_lookup_grade_literal_ungraded_is_no_grade_recorded():
    grades = {"bukhari:3": [GradeRecord("bukhari:3", raw_grade="ungraded", grader="multiple")]}
    r = lookup_grade(grades, "bukhari:3")
    assert r.status is GradeStatus.NO_GRADE_RECORDED


def test_lookup_grade_dotted_key():
    grades = {
        "bukhari:774.2": [GradeRecord("bukhari:774.2", raw_grade="Sahih", grader="Al-Albani")]
    }
    r = lookup_grade(grades, "bukhari:774.2")
    assert r.status is GradeStatus.RECORDED
    assert r.hadith_key == "bukhari:774.2"


def test_lookup_grade_unparsable_raw_still_recorded_as_raw():
    # raw exists but cannot be parsed into scholar:judgment opinions -> keep raw, no error.
    grades = {"abudawud:9": [GradeRecord("abudawud:9", raw_grade="حسن غريب", grader="unknown")]}
    r = lookup_grade(grades, "abudawud:9")
    assert r.status is GradeStatus.RECORDED
    assert r.records[0].raw_grade == "حسن غريب"


def test_grade_result_has_no_normalized_confidence_fields():
    r = lookup_grade({}, "ahmad:1")
    assert not hasattr(r, "normalized_grade")
    assert not hasattr(r, "grade_confidence")
    assert not hasattr(r, "verdict")
