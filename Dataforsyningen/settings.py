# -*- coding: utf-8 -*-
import os

from qgis.core import QgsApplication, QgsSettings
from qgis.PyQt.QtCore import QObject, pyqtSignal

# the old plugin's key path, so an upgrade keeps credentials the user already pasted
PREFIX = "plugins/Dataforsyningen/"

DEFAULTS = {
    "dataforsyningen_token": "",
    "datafordeler_apikey": "",
    "use_custom_file": False,
    "custom_qlr_file": "",
    "only_background": False,
    "catalogue_url": "https://qgisplugin.dataforsyningen.dk"
    "/qgis_plugin_dataforsyningen_datafordeler_udentoken.qlr",
    "gateway_url": "https://api.dataforsyningen.dk",
    "auth_url": "https://auth.dataforsyningen.dk",
}

KEYS_URL = "https://auth.dataforsyningen.dk/manage/keys"
LEGACY_KEYS_URL = "https://auth.dataforsyningen.dk/manage/legacy-keys"
REGISTER_URL = "https://auth.dataforsyningen.dk/register"
DATAFORDELER_URL = "https://portal.datafordeler.dk"
GUIDE_URL = (
    "https://qgisplugin.dataforsyningen.dk/qgis_plugin_dataforsyningen_vejledning.html"
)


class Settings(QObject):
    updated = pyqtSignal()

    def value(self, name):
        default = DEFAULTS[name]
        return QgsSettings().value(PREFIX + name, default, type=type(default))

    def set_value(self, name, value):
        QgsSettings().setValue(PREFIX + name, value)

    def emit_updated(self):
        self.updated.emit()

    def cache_dir(self):
        # the profile, not the install dir: a packaged plugin directory can be read-only
        path = os.path.join(
            QgsApplication.qgisSettingsDirPath(), "cache", "dataforsyningen"
        )
        os.makedirs(path, exist_ok=True)
        return path
