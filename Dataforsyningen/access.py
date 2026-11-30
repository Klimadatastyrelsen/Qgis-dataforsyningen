# -*- coding: utf-8 -*-
import json
from urllib.parse import quote

from qgis.core import QgsBlockingNetworkRequest
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest

PUBLIC_WEBSERVICES_PATH = "/api/webservices/public"

# the gateway's contract: 401 is a missing or invalid credential, 403 a credential without the grant
UNAUTHORIZED = 401
FORBIDDEN = 403


def http_get(url):
    """Returns (http status or None, body bytes)."""
    request = QNetworkRequest(QUrl(url))
    # gateway gzip carries a wrong crc32 isize footer, which makes the reply fail hard
    request.setRawHeader(b"Accept-Encoding", b"identity")
    fetcher = QgsBlockingNetworkRequest()
    # a 401 arrives as ServerExceptionError, so the status attribute decides, not the error code
    fetcher.get(request, True)
    reply = fetcher.reply()
    status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
    return status, bytes(reply.content())


def reaches(path, grants):
    """A grant covers its own path and everything below it, as the gateway resolves it."""
    return any(path == grant or path.startswith(grant + "/") for grant in grants)


class Access(object):
    def __init__(self):
        self.reachable = set()
        self.unknown = set()
        self.rejected = False

    def allows(self, path):
        # a refused credential reaches nothing, whatever the public list says
        if self.rejected:
            return False
        return path in self.reachable or path in self.unknown


class Gateway(object):
    """Works out which gateway service paths a pasted key reaches.

    KDS Auth has no endpoint a desktop client may call to list a key's own grants:
    /api/keys/introspect needs confidential client credentials. So the open public
    list answers for public services, and anything outside it is asked of the
    gateway directly, which answers 403 for a path the key does not reach.
    """

    def __init__(self, gateway_url, auth_url, token):
        self.gateway_url = gateway_url.rstrip("/")
        self.auth_url = auth_url.rstrip("/")
        self.token = token

    def public_paths(self):
        status, body = http_get(self.auth_url + PUBLIC_WEBSERVICES_PATH)
        if status != 200:
            return None
        try:
            return set(json.loads(body.decode("utf-8"))["webservices"])
        except (ValueError, KeyError, UnicodeDecodeError):
            return None

    def probe(self, path):
        url = "{}/{}?token={}".format(self.gateway_url, path, quote(self.token))
        status, _ = http_get(url)
        return status

    def resolve(self, paths, canceled=None):
        access = Access()
        is_canceled = canceled or (lambda: False)
        public = self.public_paths()
        ordered = sorted(paths)

        if public is None:
            # nothing to lean on, so every path has to be asked of the gateway itself
            for path in ordered:
                if is_canceled():
                    break
                self._probe_into(access, path)
            return access

        open_paths = [path for path in ordered if reaches(path, public)]
        hidden = [path for path in ordered if path not in open_paths]

        # one probe on an open path, so a refused key is named instead of breaking later
        if open_paths and self.probe(open_paths[0]) == UNAUTHORIZED:
            access.rejected = True
            return access
        access.reachable.update(open_paths)

        for path in hidden:
            if is_canceled():
                break
            self._probe_into(access, path)
        return access

    def _probe_into(self, access, path):
        status = self.probe(path)
        if status is None:
            access.unknown.add(path)
        elif status == UNAUTHORIZED:
            access.rejected = True
        elif status != FORBIDDEN:
            access.reachable.add(path)
