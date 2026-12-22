---
title: >-
  ADR - QGIS Plugin Authentication (Query Token vs OAuth2 / Header Auth)
subject: >-
  Why Dataforsyningen QGIS plugin v1.0.1 uses ?token= query parameters instead of OAuth2 Bearer tokens, verified against QGIS 3.34-3.44 and KDS Auth.
type: adr
status: accepted
created: 2026-12-03T15:02:00+01:00
edited: 2026-12-22T16:36:00+01:00
language: en
keywords:
  - adr
  - qgis-plugin
  - authentication
  - oauth2
  - kds-auth
  - dataforsyningen
nuvak:
  ai-agent:
    - Antigravity
  agent-skills: [nuvak-pro:nv-respr, nuvak-pro:nv-frontmatter, nuvak-pro:nv-lix]
  agent-instructions: >-
    Keep STE nv-respr style (no bold/italics/em-dashes, one line per bullet, <= 80 chars per item, LIX ~30). Refresh nuvak.readability on body edits.
  readability:
    measured: 2026-12-22T16:35:33+01:00
    scope: body
    lix: 29
    lix-band: easy
    flesch: 53.7
    flesch-band: fairly difficult
    words: 566
    periods: 115
    long-words: 136
---

# ADR: QGIS Plugin Authentication (`?token=` vs OAuth2)

## Intro

1. Verdict:
   - Management chose not to build OAuth2 or Bearer auth for the QGIS plugin.
   - Plugin `v1.0.1` keeps KDS Auth API keys in the `?token=` query parameter.
2. Scope:
   - Records gateway rules, QGIS `3.34`-`3.44` limits, risks, and mitigations.
   - Extends `README.md`, which covers gateway mechanics but not this decision.

## 1. Context

1. KDS Auth gateway contract (`api.dataforsyningen.dk`):
   - `Authorization: Bearer` accepts signed JWTs only, never API keys.
   - The new gateway ignores `http-header:token={{df_token}}`.
   - Plugin `v1.0.1` therefore rewrites gateway URLs to `?token=`.
   - `POST /api/keys/introspect` needs confidential client credentials.
   - `access.py:Gateway.resolve` probes each path (`401` bad key, `403` denied).
2. Gaps not in `README.md`:
   - Management's formal decision against OAuth2 after multi-month review.
   - Verified QGIS provider limits for OAuth2 and custom HTTP headers.
   - Plaintext `?token=` exposure surfaces and current mitigations.

## 2. QGIS Auth Limits (QGIS `3.34`-`3.44`)

Verified against QGIS docs and issue tracker (`2026-12-03`):

1. Blockers for full OAuth2 rollout:
   - Vector Tiles (`xyzvectortiles`, e.g. `skaermkort_vector_tiles`):
     - Native QGIS `OAuth2` targets `ows`, `wms`, `wfs`, and `wcs` only.
     - It does not cover Vector Tiles or XYZ tile layers out of the box.
   - Header propagation bugs:
     - `API Header` (`authcfg`) can work on `GetCapabilities` yet fail later.
     - Sub-requests (`GetMap`, `GetFeatureInfo`, tiles) can drop the header.
   - No native `API Query` `authcfg` method:
     - `?token=` cannot live in `qgis-auth.db` without gateway header support.
   - Headless, mobile, and PyQGIS friction:
     - Interactive OAuth2 breaks QGIS Server and QField without DB export.
     - PyQGIS also limits programmatic OAuth2 setup.
2. What QGIS does support:
   - Standard WMS, WFS, and WCS support `OAuth2` and `API Header` in `3.34+`.
   - Dataforsyningen mixes WMS, `xyzvectortiles`, and Datafordeleren WFS/WCS.
   - Uniform OAuth2 rollout therefore fails without workarounds or proxies.

## 3. Decision

1. Keep API-key auth via `?token=` in `Dataforsyningen` plugin `v1.0.1`.
2. Do not build OAuth2 or Bearer auth in the plugin or gateway for now.

## 4. Accepted Trade-Offs and Mitigations

Because `?token=` sits in each layer URI (`authcfg` empty), keys appear in:

- QGIS `Logmeddelelser -> Netværk` on expected `403` startup probes.
- QGIS URI dialogs (`Håndtér Utilgængelige Lag`, `Repair Data Source`).
- Saved `.qgs` / `.qgz` files on disk (risk if shared or pushed to Git).
- Forward proxies and web access logs (OWASP / RFC 6750 s2.3).
- Any other QGIS dialog or export that prints a layer datasource URI.

Mitigations:

1. Bounded key lifetimes (active in KDS Brugerstyring):
   - Personal keys expire in `14` days max (public services only).
   - Organisation keys expire in `2` years max (older tokens never expired).
   - Non-secret map data; rotate keys at `auth.dataforsyningen.dk/manage/keys`.
2. Zero plaintext user keys in plugin cache and Print Layout exports:
   - `cache/dataforsyningen/catalogue-*.qlr` keeps placeholders only.
   - Placeholders are `{{df_token}}` and `{{datafordeler_apikey}}`.
   - QGIS `3.44.16` exports (GeoPDF, `300 DPI` PNG, SVG) leak zero keys.
3. Optional plugin fix for `403` probe logs:
   - Replace `QgsBlockingNetworkRequest` in `Dataforsyningen/access.py`.
   - Use standalone `QNetworkAccessManager` (`http_probe`, QGIS proxy).
   - Expected `403` probes then stop logging `?token=` in `Netværk` logs.
4. Optional user docs note (`docs.dataforsyningen.dk/qgis-plugin`):
   - Warn users not to share `.qgs` / `.qgz` files with personal keys.
   - Remind them to rotate keys if exposed in screenshots or logs.

## 5. Future Upstream QGIS Option

Full OAuth2 or header auth is feasible later via an upstream QGIS C++ PR. That PR would wire `authcfg` (`QgsAuthManager::updateNetworkRequest`) into `QgsVectorTileDataProvider` and sub-requests, paired with gateway header support in a future QGIS LTR.
