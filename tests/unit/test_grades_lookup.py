from athar_quotes.domain.grades import GradeRecord, GradeStatus, lookup_grade


def test_lookup_grade_ungraded_is_no_grade_recorded():
    grades = {"bukhari:1": [GradeRecord("bukhari:1", raw_grade=None, grade_summary=None, grader="multiple")]}
    r = lookup_grade(grades, "bukhari:1")
    assert r.status is GradeStatus.NO_GRADE_RECORDED
    assert r.records == ()


def test_lookup_grade_ahmad_missing_is_no_grade_recorded():
    r = lookup_grade({}, "ahmad:59")
    assert r.status is GradeStatus.NO_GRADE_RECORDED


def test_lookup_grade_recorded_when_raw_present():
    grades = {"abudawud:1": [GradeRecord("abudawud:1", raw_grade="Sahih", grade_summary="Sahih", grader="Al-Albani")]}
    r = lookup_grade(grades, "abudawud:1")
    assert r.status is GradeStatus.RECORDED
    assert r.records[0].raw_grade == "Sahih"


def test_lookup_grade_ignores_empty_raw_even_with_normalized():
    # bukhari/muslim style rows: normalized_grade exists but raw_grade is empty.
    grades = {"muslim:1": [GradeRecord("muslim:1", raw_grade="", grade_summary="", grader="multiple")]}
    r = lookup_grade(grades, "muslim:1")
    assert r.status is GradeStatus.NO_GRADE_RECORDED
