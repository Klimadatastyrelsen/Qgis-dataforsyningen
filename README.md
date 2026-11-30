# Dataforsyningen - QGIS plugin

Adds a **Dataforsyningen** menu to QGIS with the webservices from Dataforsyningen and
Datafordeleren.

Version 1.0.0 is a rewrite. Everything before it was built against the retired
Brugerstyring and stops working under KDS Auth; that code is still in this repository's
history. The plugin folder, menu, settings page and setting keys are unchanged, so an
existing install upgrades in place and keeps the credentials the user already pasted.

## What changed

The old plugin asked `GET api.dataforsyningen.dk/userpermissions/<token>` which services a
token reached. That endpoint belonged to the old Brugerstyring, takes its token in the URL
path, and the gateway in front of it now answers 401 before the request arrives, so the
menu came up empty.

KDS Auth has no endpoint a desktop client may call to list its own key's grants -
`POST /api/keys/introspect` needs confidential client credentials, which cannot live in a
plugin. So the menu asks the gateway itself: one request per service path in the catalogue,
six as it stands. The gateway answers 403 for a path the key does not reach and 401 for a
key it refuses, which is all the menu needs.

The open `GET auth.dataforsyningen.dk/api/webservices/public` list is deliberately not
used. The gateway weighs that list for a bearer access token only; an api key is held to
its own grants alone (`adaptor/src/authorize.ts`, where `publicIndex` is read inside
`authorizeJwt` and nowhere else). A key whose products do not include a public service is
refused it, so trusting the list would show layers that then fail.

The key travels as the `?token=` query parameter. It cannot be sent as a Bearer token: the
gateway treats a Bearer as a signed JWT access token and never falls back to key
introspection, so a key sent that way is always refused.

The published catalogue does not put it there. All 106 of its gateway layers carry
`http-header:token={{df_token}}`, a QGIS provider setting that sends the key as a `token`
request header - which the old gateway read and the new one cannot see, so every one of
those layers failed with "Download of capabilities failed: Unauthorized". The plugin
therefore drops that setting and appends the key to the layer url instead. Inside a QGIS
datasource uri `&` separates pairs, so where the url already has a query the separator
stays percent encoded.

That rewrite belongs in the catalogue, not here. Delete `move_token_to_query` once the
published file carries `?token={{df_token}}` in the url, the way it already does for the
Datafordeler apikey on the same layers.

## Also fixed

- Credentials are no longer written to the cached catalogue. The cache holds the raw file
  and the key is substituted in memory on each load.
- The catalogue cache lives in the QGIS profile instead of the plugin install directory,
  which may be read-only.
- A live Datafordeler key baked into the published catalogue is folded back to the
  placeholder, so nobody rides on someone else's key.
- Loading runs in a `QgsTask`, so a slow gateway no longer freezes the QGIS window.
- Broken catalogue XML is detected. `QDomDocument.setContent` returns a tuple under PyQt,
  and the old truthiness check silently accepted a truncated file.
- The vendored `qgissettingmanager` copy is gone, with the `.ui` file and its
  `QLayout.setMargin` call, which no longer exists in Qt 5 or 6.

## Install for testing

```sh
# QGIS4 on 4.x, QGIS3 on 3.x
PLUGINS=~/.local/share/QGIS/QGIS4/profiles/default/python/plugins
mkdir -p "$PLUGINS" && ln -s "$PWD/Dataforsyningen" "$PLUGINS/"
```

Restart QGIS and enable **Dataforsyningen** under Plugins -> Manage and Install Plugins.
Paste a key under Settings -> Options -> Dataforsyningen. Create one at
[auth.dataforsyningen.dk/manage/keys](https://auth.dataforsyningen.dk/manage/keys); a token
from the old Brugerstyring is claimed at
[/manage/legacy-keys](https://auth.dataforsyningen.dk/manage/legacy-keys).

A personal key lasts at most 14 days and reaches only the public services. For a longer
life or for hidden products, create the key in an organisation.

## Danish strings

The UI is English in the source and Danish through `i18n/da.qm`, which is what users see:
the plugin falls back to `da` when QGIS has no locale set. After changing a `tr()` string,
rebuild it:

```sh
lrelease Dataforsyningen/i18n/da.ts -qm Dataforsyningen/i18n/da.qm
```

## Tests

The tests need the QGIS python bindings on `PYTHONPATH`:

```sh
PYTHONPATH=/path/to/qgis/share/qgis/python python3 -m unittest discover -s tests
```
