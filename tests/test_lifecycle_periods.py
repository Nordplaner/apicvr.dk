"""Tests for how `startdate`/`enddate` are read from `livsforloeb`.

The bug these guard against: `enddate` came from `livsforloeb[0]`, the oldest
lifecycle period. A unit that closed and reopened (P-nr 1007863329 under CVR
25604113: 2000-08-29 → 2000-09-07, then 2000-09-08 → open) was reported as
closed since 2000-09-07, and FGUplaner hid it from its address picker.
"""

import pytest

from apis import searchcvr


def period(start, end):
    return {"periode": {"gyldigFra": start, "gyldigTil": end}}


REOPENED = [period("2000-08-29", "2000-09-07"), period("2000-09-08", None)]
REOPENED_REVERSED = list(reversed(REOPENED))
CLOSED_TWICE = [period("2000-01-01", "2005-06-30"), period("2010-01-01", "2015-12-31")]
SINGLE_OPEN = [period("2001-02-03", None)]
SINGLE_CLOSED = [period("2001-02-03", "2020-04-30")]


def p_unit(livsforloeb):
    return {"pNummer": 1007863329, "livsforloeb": livsforloeb}


def company(livsforloeb):
    return {"livsforloeb": livsforloeb}


@pytest.mark.parametrize(
    "livsforloeb, enddate",
    [
        (REOPENED, None),
        (REOPENED_REVERSED, None),
        (CLOSED_TWICE, "2015-12-31"),
        (list(reversed(CLOSED_TWICE)), "2015-12-31"),
        (SINGLE_OPEN, None),
        (SINGLE_CLOSED, "2020-04-30"),
        ([], None),
    ],
)
class TestEnddate:
    def test_p_unit_enddate_is_from_the_current_period(self, livsforloeb, enddate):
        assert searchcvr.format_p_unit_data(p_unit(livsforloeb))["enddate"] == enddate

    def test_company_enddate_is_from_the_current_period(self, livsforloeb, enddate):
        assert searchcvr.format_company_data(company(livsforloeb), "25604113")["enddate"] == enddate


@pytest.mark.parametrize(
    "livsforloeb, startdate",
    [
        (REOPENED, "2000-08-29"),
        (REOPENED_REVERSED, "2000-08-29"),
        (SINGLE_CLOSED, "2001-02-03"),
        ([], None),
    ],
)
def test_p_unit_startdate_is_from_the_first_period(livsforloeb, startdate):
    assert searchcvr.format_p_unit_data(p_unit(livsforloeb))["startdate"] == startdate


def test_ignores_malformed_periods():
    livsforloeb = [None, {"periode": None}, "junk", period("2000-08-29", "2000-09-07")]

    data = searchcvr.format_p_unit_data(p_unit(livsforloeb))

    assert data["enddate"] == "2000-09-07"
    assert data["startdate"] == "2000-08-29"


def test_empty_gyldig_til_counts_as_open():
    livsforloeb = [period("2000-08-29", "2000-09-07"), period("2000-09-08", "")]

    assert searchcvr.format_p_unit_data(p_unit(livsforloeb))["enddate"] is None
