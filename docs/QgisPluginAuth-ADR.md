---
title: ADR - QGIS Plugin Authentication Architecture (Query Token vs OAuth2 / Header Auth)
subject: >-
  Architecture decision record documenting why Dataforsyningen QGIS plugin
  v1.0.1 uses ?token= query parameters instead of OAuth2 Bearer tokens,
  verified against QGIS 3.34-3.44 capabilities and KDS Auth constraints.
type: adr
status: accepted
created: 2026-12-03T15:02:00+01:00
edited: 2026-12-04T15:48:00+01:00
ai-agent:
  - Antigravity
language: en
keywords:
  - adr
  - qgis-plugin
  - authentication
  - oauth2
  - kds-auth
  - dataforsyningen
---

# ADR: QGIS Plugin Authentication (`?token=` vs OAuth2 / Header Auth)

## Intro

1. Verdict:
   - Management decided that OAuth2 / Bearer token authentication will not be
     implemented for the Dataforsyningen QGIS plugin in the foreseeable future.
   - The plugin (`v1.0.1`) continues to authenticate via KDS Auth API keys in
     the `?token=` query parameter.
2. Scope:
   - Documents the gateway constraints, verified QGIS `3.34`-`3.44` auth
     limitations, accepted security trade-offs, and mitigations.
   - Extends `README.md`, which covers gateway mechanics but not the management
     decision or QGIS OAuth2/security trade-offs.

## 1. Context (Already in `README.md`)

1. KDS Auth gateway contract (`api.dataforsyningen.dk`):
   - `Authorization: Bearer` is reserved strictly for signed JWT access tokens
     and never falls back to API-key introspection (`README.md`).
   - The old `token` HTTP header (`http-header:token={{df_token}}`) is no longer
     read by the new gateway, so `v1.0.1` rewrites gateway URLs to `?token=`.
   - KDS Auth has no desktop-callable key-permissions endpoint (`POST
     /api/keys/introspect` requires confidential client credentials), so
     `access.py:Gateway.resolve` probes each gateway path in the catalogue at
     startup (`401` = rejected key, `403` = no access to path).
2. What `README.md` does not yet document:
   - Management's formal decision not to pursue OAuth2 / Bearer tokens after
     multi-month evaluation.
   - QGIS's concrete provider limitations for OAuth2 and custom HTTP headers.
   - The resulting plaintext `?token=` exposure across QGIS UI/files and how it
     is mitigated.

## 2. Verification of QGIS Auth Limitations (QGIS `3.34`-`3.44`)

Fact-checked against current QGIS documentation and issue tracker (`2026-12-03`):

1. Where the concern is confirmed (blocks a full OAuth2 rollout):
   - Vector Tiles (`xyzvectortiles`, e.g. `skaermkort_vector_tiles`):
     - QGIS's native `OAuth2` auth method targets `ows`, `wms`, `wfs`, and `wcs`
       providers only, not Vector Tiles or XYZ tile layers out of the box.
   - Header propagation bugs across sub-requests:
     - Documented QGIS bugs exist where `API Header` (`authcfg`) or custom
       headers succeed on `GetCapabilities` but fail to propagate to subsequent
       `GetMap`, `GetFeatureInfo`, or tile requests (especially for Vector Tiles
       or when capabilities XML URLs differ in scheme/host).
   - No native `API Query` `authcfg` method:
     - QGIS lacks a built-in `authcfg` method for query-string parameters, so
       `?token=` cannot be abstracted into `qgis-auth.db` without gateway header
       support.
   - Headless / mobile / PyQGIS friction:
     - Interactive OAuth2 redirects break headless QGIS Server and mobile QField
       sync without manual auth-DB export, and PyQGIS restricts programmatic
       OAuth2 setup.
2. Nuance (what QGIS does support):
   - Standard WMS, WFS, and WCS providers do support `OAuth2`
     (`QgsAuthOAuth2Method`) and `API Header` (`authcfg`) in QGIS `3.34+` when
     backed by a header-accepting gateway.
   - However, because Dataforsyningen's catalogue combines WMS and
     `xyzvectortiles` (and Datafordeleren WFS/WCS), OAuth2 cannot be rolled out
     uniformly across all plugin layer types without workarounds or local
     proxies.

## 3. Decision

1. Keep API-key authentication via `?token=` in `Dataforsyningen` plugin
   `v1.0.1` for the foreseeable future.
2. Do not implement OAuth2 / Bearer token auth in the plugin or gateway.

## 4. Accepted Trade-Offs and Mitigations

Because `?token=` is embedded in every gateway layer's datasource URI (with
`authcfg` empty), the plaintext key is visible in:

- QGIS `Logmeddelelser -> Netværk` on every expected `403` startup probe.
- QGIS UI dialogs showing datasource URIs (`Håndtér Utilgængelige Lag`,
  `Repair Data Source`, layer properties).
- Saved `.qgs` / `.qgz` project files on disk (risk if shared with colleagues or
  committed to Git).
- Corporate forward proxies and web server access logs (OWASP / RFC 6750 §2.3).
- Observed so far; any other QGIS dialog, export, or diagnostic panel that
  renders a layer's datasource URI may also expose `?token=`.

Mitigations:

1. Bounded key lifetimes and scoped access (already active in KDS Brugerstyring):
   - Personal keys expire after at most `14` days (public services only) and
     organisation keys after at most `2` years; an improvement over the old
     Brugerstyring where tokens never expired.
   - Risk is further bounded because these map services are not deeply secret
     data, and keys can be revoked/rotated at
     `https://auth.dataforsyningen.dk/manage/keys`.
2. Zero plaintext user keys in plugin catalogue cache and Print Layout exports:
   - `<QGIS-profil>/cache/dataforsyningen/catalogue-*.qlr` stores placeholders
     only (`{{df_token}}`, `{{datafordeler_apikey}}`) for user keys.
   - Print Layout exports from QGIS `3.44.16` (GeoPDF, `300 DPI` PNG, SVG)
     contain zero `token=`/`apikey=` leaks (`2026-12-04`).
3. Silence startup `403` probe logs (optional plugin improvement):
   - Replace `QgsBlockingNetworkRequest` in `Dataforsyningen/access.py` probes
     with a standalone `QNetworkAccessManager` (`http_probe`, respecting QGIS
     proxy) so expected `403`s do not log `?token=` in QGIS `Netværk` logs.
4. User documentation note (optional):
   - Remind users on `docs.dataforsyningen.dk/qgis-plugin` not to share `.qgs` /
     `.qgz` files containing personal keys (or to rotate keys if exposed in
     screenshots/logs).

## 5. Future Upstream QGIS Option

Full OAuth2/header support in QGIS is technically feasible later via an upstream
C++ PR (or sponsoring a core dev) wiring `authcfg` /
`QgsAuthManager::updateNetworkRequest` into `QgsVectorTileDataProvider` and
sub-requests, once paired with gateway header support and shipped in a QGIS LTR.
