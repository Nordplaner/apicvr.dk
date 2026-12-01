# Changelog

## Unreleased

### Fixed

- `enddate` for produktionsenheder og virksomheder læses nu fra den **nuværende**
  livsforløbsperiode i stedet for den første. En p-enhed, der blev lukket og
  genåbnet, blev tidligere rapporteret som lukket siden sin første lukning —
  P-nr 1007863329 (CVR 25604113) havde `enddate: 2000-09-07`, selvom den er aktiv.
  `startdate` for p-enheder er stadig den tidligste periodes start.

- `GET /api/v1/{cvrNumber}` returnerer nu **alle** produktionsenheder. Tidligere
  blev Elastic Search-forespørgslen afkortet til 1000 hits, så virksomheder med
  flere p-enheder mistede resten uden nogen indikation i svaret — Københavns
  Kommune (CVR 64942212) returnerede 1000 af sine 2645 p-enheder. P-numrene
  hentes nu i batches, og `p_units` er sorteret stigende efter `p_number`.
