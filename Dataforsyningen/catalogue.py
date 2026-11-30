# -*- coding: utf-8 -*-
import hashlib
import os
import re
import time
from urllib.parse import urlparse

from qgis.core import QgsFeedback, QgsMessageLog, QgsTask
from qgis.PyQt.QtCore import pyqtSignal

from .access import Access, Gateway, http_get
from .qlr import Catalogue

MAX_AGE_SECONDS = 12 * 60 * 60

# the published catalogue has one live Datafordeler key baked in instead of the placeholder
_LITERAL_APIKEY = re.compile(r"(?i)(apikey=)[A-Za-z0-9_\-]{32,}")

# raw xml, so the uri pair separator reads as &amp; here
_HEADER_TOKEN = re.compile(r"(&amp;)?http-header:token=\{\{df_token\}\}")
_GATEWAY_URL = re.compile(r"url=(https://api\.dataforsyningen\.dk/[^&\"\'<\s]*)")


def log_message(message):
    QgsMessageLog.logMessage(message, "Dataforsyningen plugin")


def _url_with_token(match):
    url = match.group(1)
    # & separates pairs in a qgis uri, so a second query parameter stays percent encoded
    if "?" in url:
        return "url=" + url + "%26token%3D{{df_token}}"
    return "url=" + url + "?token={{df_token}}"


def move_token_to_query(text):
    """Carries the key in the url instead of a token request header.

    The catalogue sends it as an http-header, which the gateway cannot see: it weighs a
    token query parameter or an Authorization bearer and nothing else.
    """
    return _GATEWAY_URL.sub(_url_with_token, _HEADER_TOKEN.sub("", text))


def apply_credentials(text, token, apikey):
    # never let a user ride on a key baked into the catalogue: fold it back to the placeholder
    text = _LITERAL_APIKEY.sub(r"\1{{datafordeler_apikey}}", text)
    text = move_token_to_query(text)
    return text.replace("{{df_token}}", token).replace(
        "{{datafordeler_apikey}}", apikey
    )


def cache_path(settings):
    digest = hashlib.sha256(settings.value("catalogue_url").encode()).hexdigest()[:16]
    return os.path.join(settings.cache_dir(), "catalogue-" + digest + ".qlr")


def read_catalogue_text(settings, feedback=None):
    """The raw catalogue, from cache while it is fresh, else from the network.

    Cached without credentials in it, so a pasted key never reaches the disk.
    """
    path = cache_path(settings)
    if os.path.exists(path) and time.time() - os.path.getmtime(path) < MAX_AGE_SECONDS:
        with open(path, encoding="utf-8") as handle:
            return handle.read(), None

    url = settings.value("catalogue_url")
    status, body = http_get(url, feedback)
    if status != 200:
        log_message("Catalogue request to {} answered {}".format(url, status))
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                return handle.read(), "stale"
        return None, "unreachable"

    text = body.decode("utf-8")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return text, None


def read_local_text(settings):
    path = settings.value("custom_qlr_file")
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as handle:
        return handle.read()


class LoadTask(QgsTask):
    """Fetches the catalogue and resolves key access off the main thread."""

    loaded = pyqtSignal()

    def __init__(self, settings):
        super(LoadTask, self).__init__("Loading the Dataforsyningen catalogue")
        self.settings = settings
        # carries cancellation into the blocking requests, so a quit does not wait on them
        self.feedback = QgsFeedback()
        self.catalogue = None
        self.local_catalogue = None
        self.access = Access()
        self.catalogue_error = None

    def cancel(self):
        self.feedback.cancel()
        super(LoadTask, self).cancel()

    def run(self):
        token = self.settings.value("dataforsyningen_token")
        apikey = self.settings.value("datafordeler_apikey")

        text, self.catalogue_error = read_catalogue_text(self.settings, self.feedback)
        if text is not None:
            self.catalogue = Catalogue(apply_credentials(text, token, apikey))

        if self.settings.value("use_custom_file"):
            local = read_local_text(self.settings)
            if local is not None:
                self.local_catalogue = Catalogue(
                    apply_credentials(local, token, apikey)
                )

        if self.catalogue is not None and token:
            self.access = Gateway(
                self.settings.value("gateway_url"),
                token,
                self.feedback,
            ).resolve(self.gateway_paths())
        return not self.isCanceled()

    def gateway_paths(self):
        host = urlparse(self.settings.value("gateway_url")).netloc.lower()
        return {
            layer["path"]
            for group in self.catalogue.groups()
            for layer in group["layers"]
            if layer["host"] == host
        }

    def finished(self, result):
        if result:
            self.loaded.emit()
