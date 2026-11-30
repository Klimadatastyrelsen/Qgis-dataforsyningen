# -*- coding: utf-8 -*-
from urllib.parse import quote

from qgis.core import QgsBlockingNetworkRequest
from qgis.PyQt.QtCore import QUrl
from qgis.PyQt.QtNetwork import QNetworkRequest

# gatewayens kontrakt: 401 er manglende eller ugyldig nøgle, 403 er nøgle uden adgang
UNAUTHORIZED = 401
FORBIDDEN = 403


def http_get(url, feedback=None):
    """Returnerer (http-status eller None, svarets bytes)."""
    request = QNetworkRequest(QUrl(url))
    # gatewayens gzip har forkert crc32 isize-footer og vælter svaret
    request.setRawHeader(b"Accept-Encoding", b"identity")
    fetcher = QgsBlockingNetworkRequest()
    # 401 kommer som ServerExceptionError, så statuskoden afgør, ikke fejlkoden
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
        # en afvist nøgle rækker ingen steder, så én 401 skjuler alt
        if self.rejected:
            return False
        return path in self.reachable or path in self.unknown


class Gateway(object):
    """Spørger gatewayen om hver sti: kds auth oplyser ikke en nøgles egne adgange."""

    # den offentlige tjenesteliste gælder kun bearer-tokens, aldrig en api-nøgle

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
