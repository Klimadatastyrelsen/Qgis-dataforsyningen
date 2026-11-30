# -*- coding: utf-8 -*-
from urllib.parse import quote

from qgis.core import QgsBlockingNetworkRequest
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest

# the gateway's contract: 401 is a missing or invalid credential, 403 a credential without the grant
UNAUTHORIZED = 401
FORBIDDEN = 403


def http_get(url, feedback=None):
    """Returns (http status or None, body bytes)."""
    request = QNetworkRequest(QUrl(url))
    # gateway gzip carries a wrong crc32 isize footer, which makes the reply fail hard
    request.setRawHeader(b"Accept-Encoding", b"identity")
    fetcher = QgsBlockingNetworkRequest()
    # a 401 arrives as ServerExceptionError, so the status attribute decides, not the error code
    fetcher.get(request, True, feedback)
    reply = fetcher.reply()
    status = reply.attribute(QNetworkRequest.Attribute.HttpStatusCodeAttribute)
    return status, bytes(reply.content())


class Access(object):
    def __init__(self):
        self.reachable = set()
        self.unknown = set()
        self.rejected = False

    def allows(self, path):
        # a refused credential reaches nothing, so one 401 hides every layer
        if self.rejected:
            return False
        return path in self.reachable or path in self.unknown


class Gateway(object):
    """Works out which gateway service paths a pasted key reaches.

    KDS Auth has no endpoint a desktop client may call to list a key's own grants:
    /api/keys/introspect needs confidential client credentials. So every path is
    asked of the gateway itself, which answers 403 for a path the key does not
    reach. The public service list is no help: the gateway weighs it for a bearer
    access token only, and an api key is held to its own grants alone.
    """

    def __init__(self, gateway_url, token, feedback=None):
        self.gateway_url = gateway_url.rstrip("/")
        self.token = token
        self.feedback = feedback

    def probe(self, path):
        url = "{}/{}?token={}".format(self.gateway_url, path, quote(self.token))
        status, _ = http_get(url, self.feedback)
        return status

    def resolve(self, paths):
        access = Access()
        for path in sorted(paths):
            if self._canceled():
                break
            self._probe_into(access, path)
        return access

    def _canceled(self):
        return self.feedback is not None and self.feedback.isCanceled()

    def _probe_into(self, access, path):
        status = self.probe(path)
        if status is None:
            access.unknown.add(path)
        elif status == UNAUTHORIZED:
            access.rejected = True
        elif status != FORBIDDEN:
            access.reachable.add(path)
