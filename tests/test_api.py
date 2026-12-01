"""HTTP-level tests for the routes, run through FastAPI's TestClient.

They pin the JSON that FGUplaner's `Cvr::Client` parses from `/api/v1/{cvr}`
and render every page, so a framework upgrade (FastAPI, Starlette, pydantic,
Jinja2) cannot change either without a failing test.
"""

import os
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from apis import searchcvr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CVR = 25604113

COMPANY = {
    "cvrNummer": CVR,
    "reklamebeskyttet": False,
    "telefaxNummer": None,
    "livsforloeb": [{"periode": {"gyldigFra": "2000-08-29", "gyldigTil": None}}],
    "penheder": [{"pNummer": 1007863329}, {"pNummer": 1003456789}],
    "virksomhedMetadata": {
        "nyesteNavn": {"navn": "Nordplaner ApS"},
        "nyesteBeliggenhedsadresse": {
            "vejnavn": "Testvej",
            "husnummerFra": 12,
            "bogstavFra": "B",
            "etage": "2",
            "postnummer": 8000,
            "postdistrikt": "Aarhus C",
            "bynavn": None,
            "conavn": None,
        },
        "nyesteKontaktoplysninger": ["12345678", "info@nordplaner.dk", "https://nordplaner.dk"],
        "stiftelsesDato": "2000-08-29",
        "nyesteErstMaanedsbeskaeftigelse": {"antalAnsatte": 10},
        "nyesteHovedbranche": {"branchekode": "620100", "branchetekst": "Computerprogrammering"},
        "nyesteVirksomhedsform": {
            "virksomhedsformkode": 80,
            "langBeskrivelse": "Anpartsselskab",
            "kortBeskrivelse": "APS",
        },
        "sammensatStatus": "Normal",
        "nyesteStatus": None,
    },
}


def p_unit(p_number, name, end):
    return {
        "pNummer": p_number,
        "reklamebeskyttet": True,
        "telefaxNummer": None,
        "livsforloeb": [{"periode": {"gyldigFra": "2000-09-08", "gyldigTil": end}}],
        "produktionsEnhedMetadata": {
            "nyesteNavn": {"navn": name},
            "nyesteBeliggenhedsadresse": {"vejnavn": "Skolegade", "husnummerFra": 1, "postnummer": 8000, "postdistrikt": "Aarhus C"},
            "nyesteKontaktoplysninger": None,
            "nyesteErstMaanedsbeskaeftigelse": None,
            "nyesteHovedbranche": {"branchekode": "853100", "branchetekst": "Gymnasier"},
        },
    }


# The index returns production units in arbitrary order; the API sorts them.
P_UNITS = [p_unit(1007863329, "Afdeling Syd", None), p_unit(1003456789, "Afdeling Nord", "2020-04-30")]

EXPECTED_COMPANY = {
    "vat": CVR,
    "name": "Nordplaner ApS",
    "address": "Testvej 12B, 2",
    "zipcode": 8000,
    "city": "Aarhus C",
    "cityname": None,
    "protected": False,
    "phone": "12345678",
    "email": "info@nordplaner.dk",
    "fax": None,
    "startdate": "2000-08-29",
    "enddate": None,
    "employees": 10,
    "addressco": None,
    "industrycode": "620100",
    "industrydesc": "Computerprogrammering",
    "companycode": 80,
    "companydesc": "Anpartsselskab",
    "bankrupt": False,
    "status": "Normal",
    "companytypeshort": "APS",
    "website": "https://nordplaner.dk",
    "version": 1,
}


def expected_p_unit(p_number, name, end):
    return {
        "p_number": p_number,
        "name": name,
        "address": "Skolegade 1",
        "zipcode": 8000,
        "city": "Aarhus C",
        "cityname": None,
        "addressco": None,
        "phone": None,
        "email": None,
        "website": None,
        "fax": None,
        "startdate": "2000-09-08",
        "enddate": end,
        "industrycode": "853100",
        "industrydesc": "Gymnasier",
        "employees": None,
        "protected": True,
    }


EXPECTED_P_UNITS = [
    expected_p_unit(1003456789, "Afdeling Nord", "2020-04-30"),
    expected_p_unit(1007863329, "Afdeling Syd", None),
]


class FakeResponse:
    def __init__(self, body, status_code=200):
        self.status_code = status_code
        self.text = "fake"
        self._body = body

    def json(self):
        return self._body


def company_hits(*companies):
    return FakeResponse({"hits": {"total": len(companies), "hits": [{"_source": {"Vrvirksomhed": c}} for c in companies]}})


def p_unit_hits(units):
    return FakeResponse({"hits": {"hits": [{"_source": {"VrproduktionsEnhed": u}} for u in units]}})


@pytest.fixture(scope="module")
def client():
    # Jinja2Templates resolves "frontend/templates" against the working directory.
    cwd = os.getcwd()
    os.chdir(ROOT)
    try:
        from app.main import app

        yield TestClient(app)
    finally:
        os.chdir(cwd)


@pytest.fixture
def virk(request):
    """Stands in for distribution.virk.dk: one company and its production units."""
    companies = getattr(request, "param", (COMPANY,))
    with patch.object(searchcvr.requests, "request", return_value=company_hits(*companies)) as company_search, patch.object(
        searchcvr.requests, "post", return_value=p_unit_hits(P_UNITS)
    ) as p_unit_search:
        yield company_search, p_unit_search


class TestCompanyLookup:
    def test_returns_the_company_with_its_production_units(self, client, virk):
        response = client.get(f"/api/v1/{CVR}")

        assert response.status_code == 200
        assert response.headers["content-type"] == "application/json"
        assert response.json() == {**EXPECTED_COMPANY, "p_units": EXPECTED_P_UNITS}

    def test_omits_production_units_when_not_requested(self, client, virk):
        _, p_unit_search = virk

        response = client.get(f"/api/v1/{CVR}", params={"include_p_units": "false"})

        assert response.json() == EXPECTED_COMPANY
        p_unit_search.assert_not_called()

    @pytest.mark.parametrize("virk", [()], indirect=True)
    def test_reports_an_unknown_cvr_in_the_body(self, client, virk):
        response = client.get("/api/v1/12345678")

        assert response.status_code == 200
        assert response.json() == {"error": "NOT_FOUND"}

    def test_reports_an_upstream_failure_in_the_body(self, client):
        with patch.object(searchcvr.requests, "request", return_value=FakeResponse({}, status_code=503)):
            response = client.get(f"/api/v1/{CVR}")

        assert response.status_code == 200
        assert response.json() == {"error": "HTTP_ERROR", "status": 503, "message": "fake"}

    def test_rejects_a_non_numeric_cvr(self, client, virk):
        company_search, _ = virk

        response = client.get("/api/v1/nordplaner")

        assert response.status_code == 422
        company_search.assert_not_called()


class TestPages:
    @pytest.mark.parametrize("path", ["/", "/en/", "/da/mcp", "/en/mcp", "/da/search/", "/da/kapitalsog/", "/docs"])
    def test_renders_static_page(self, client, path):
        response = client.get(path)

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")

    @pytest.mark.parametrize("path", [f"/da/virksomhed/{CVR}", f"/en/company/{CVR}"])
    def test_renders_company_page(self, client, virk, path):
        response = client.get(path)

        assert response.status_code == 200
        assert "Nordplaner ApS" in response.text
        assert "Testvej 12B, 2" in response.text

    @pytest.mark.parametrize("path", ["/da/virksomhed/nordplaner", "/en/company/nordplaner"])
    def test_renders_company_page_for_an_invalid_cvr(self, client, virk, path):
        company_search, _ = virk

        response = client.get(path)

        assert response.status_code == 200
        company_search.assert_not_called()

    def test_redirects_the_bare_mcp_path(self, client):
        response = client.get("/mcp", follow_redirects=False)

        assert response.status_code == 301
        assert response.headers["location"] == "/da/mcp"

    def test_serves_the_openapi_schema(self, client):
        response = client.get("/openapi.json")

        assert response.status_code == 200
        assert "/api/v1/{cvrNumber}" in response.json()["paths"]

    def test_renders_capital_increases(self, client):
        entry = {
            "offentliggoerelseId": 42,
            "registreringTidsstempel": "2024-01-02",
            "offentliggoerelseTidsstempel": "2024-01-03",
            "cvrNummer": CVR,
            "hovednavn": "Nordplaner ApS",
            "formatted_tekst": "Kapitalforhøjelse",
        }
        with patch("app.main.show_capital_result", return_value=[entry]) as capital_search:
            response = client.get(f"/da/kapitalindsigt/{CVR}")

        assert response.status_code == 200
        assert "Kapitalforhøjelse" in response.text
        capital_search.assert_called_once_with(str(CVR))


class TestStats:
    @pytest.fixture(autouse=True)
    def stats_password(self, monkeypatch):
        monkeypatch.setenv("STATS_PASSWORD", "hemmeligt")

    def test_renders_the_dashboard_for_the_right_password(self, client):
        response = client.get("/stats", auth=("admin", "hemmeligt"))

        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/html")

    @pytest.mark.parametrize("auth", [None, ("admin", "forkert")])
    def test_refuses_without_the_right_password(self, client, auth):
        response = client.get("/stats", auth=auth)

        assert response.status_code == 401
