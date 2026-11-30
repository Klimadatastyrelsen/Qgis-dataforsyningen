# -*- coding: utf-8 -*-
import os

from qgis.core import QgsApplication, QgsProject, Qgis
from qgis.PyQt.QtCore import QCoreApplication, QSettings, QTranslator, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QIcon
from qgis.PyQt.QtWidgets import QAction, QMenu, QPushButton

from .catalogue import LoadTask, log_message
from .locator import LayerLocatorFilter
from .options import OBJECT_NAME, OptionsPageFactory
from .settings import GUIDE_URL, Settings

BACKGROUND_GROUP = "Baggrundskort"


class DataforsyningenPlugin(object):
    def __init__(self, iface):
        self.iface = iface
        self.settings = Settings()
        self.settings.updated.connect(self.reload)
        self.options_factory = None
        self.locator_filter = None
        self.menu = None
        self.submenus = []
        self.actions = []
        self.task = None
        self._install_translator()

    def _install_translator(self):
        locale = QSettings().value("locale/userLocale") or "da"
        path = os.path.join(
            os.path.dirname(__file__), "i18n", "{}.qm".format(locale[0:2])
        )
        if os.path.exists(path):
            self.translator = QTranslator()
            self.translator.load(path)
            QCoreApplication.installTranslator(self.translator)

    def tr(self, message):
        return QCoreApplication.translate("Dataforsyningen", message)

    # lifecycle

    def initGui(self):
        self.options_factory = OptionsPageFactory(self.settings)
        self.options_factory.setTitle(self.tr("Dataforsyningen"))
        self.iface.registerOptionsWidgetFactory(self.options_factory)

        self.locator_filter = LayerLocatorFilter()
        self.iface.registerLocatorFilter(self.locator_filter)

        self.create_menu()

    def unload(self):
        if self.options_factory:
            self.iface.unregisterOptionsWidgetFactory(self.options_factory)
            self.options_factory = None
        if self.locator_filter:
            self.iface.deregisterLocatorFilter(self.locator_filter)
            self.locator_filter = None
        self.clear_menu()

    def reload(self):
        self.clear_menu()
        self.create_menu()

    def create_menu(self):
        menu_bar = self.iface.mainWindow().menuBar()
        self.menu = QMenu(menu_bar)
        self.menu.setTitle(self.tr("Dataforsyningen"))
        menu_bar.insertMenu(self.iface.firstRightStandardMenu().menuAction(), self.menu)
        self.start_load()

    def clear_menu(self):
        for submenu in self.submenus:
            submenu.deleteLater()
        self.submenus = []
        self.actions = []
        if self.menu:
            self.menu.deleteLater()
            self.menu = None

    def start_load(self):
        self.task = LoadTask(self.settings)
        self.task.loaded.connect(self.fill_menu)
        QgsApplication.taskManager().addTask(self.task)

    # menu

    def fill_menu(self):
        if not self.menu:
            return
        entries = []
        for source, group in self.visible_groups():
            submenu = QMenu(self.menu)
            submenu.setTitle(group["name"])
            for layer in group["layers"]:
                action = QAction(layer["name"], self.iface.mainWindow())
                action.triggered.connect(self.opener(source, layer["id"]))
                submenu.addAction(action)
                self.actions.append(action)
                entries.append(
                    {
                        "name": layer["name"],
                        "category": group["name"],
                        "haystack": self.haystack(group["name"], layer["name"]),
                        "action": action,
                    }
                )
            self.menu.addMenu(submenu)
            self.submenus.append(submenu)

        self.locator_filter.set_entries(entries)
        self.menu.addSeparator()
        self.menu.addAction(self.about_action())
        self.report()

    @staticmethod
    def haystack(category, name):
        text = "{} {}".format(category, name).lower()
        for separator in ("/", "-", "_"):
            text = text.replace(separator, " ")
        return text

    def visible_groups(self):
        """The groups to offer, as (source, group) with unreachable layers dropped."""
        candidates = []
        if self.task.catalogue:
            candidates += [
                ("remote", group)
                for group in self.task.catalogue.groups()
                if self.keep_group(group)
            ]
        if self.task.local_catalogue:
            candidates += [
                ("local", group) for group in self.task.local_catalogue.groups()
            ]

        visible = []
        for source, group in candidates:
            layers = [
                layer for layer in group["layers"] if self.keep_layer(source, layer)
            ]
            if layers:
                visible.append((source, {"name": group["name"], "layers": layers}))
        return visible

    def keep_group(self, group):
        only_background = self.settings.value(
            "use_custom_file"
        ) and self.settings.value("only_background")
        return group["name"] == BACKGROUND_GROUP if only_background else True

    def keep_layer(self, source, layer):
        if source == "local":
            return True
        if "datafordeler" in layer["host"]:
            return bool(self.settings.value("datafordeler_apikey"))
        return self.task.access.allows(layer["path"])

    def opener(self, source, layer_id):
        return lambda: self.open_layer(source, layer_id)

    def open_layer(self, source, layer_id):
        catalogue = (
            self.task.local_catalogue if source == "local" else self.task.catalogue
        )
        node = catalogue.maplayer_node(layer_id)
        if node is None:
            log_message("No map layer {} in the catalogue".format(layer_id))
            return
        QgsProject.instance().readLayer(node)

    def about_action(self):
        icon = QIcon(
            os.path.join(os.path.dirname(__file__), "images", "icon_about.png")
        )
        action = QAction(icon, self.tr("About the plugin") + "...", self.menu)
        action.triggered.connect(lambda: QDesktopServices.openUrl(QUrl(GUIDE_URL)))
        self.actions.append(action)
        return action

    # messages

    def report(self):
        token = self.settings.value("dataforsyningen_token")
        access = self.task.access

        if self.task.catalogue_error == "unreachable":
            self.warn(
                self.tr("No contact to Dataforsyningen"),
                self.tr("The layer catalogue could not be downloaded."),
            )
            return
        if self.task.catalogue_error == "stale":
            self.warn(
                self.tr("Dataforsyningen"),
                self.tr("Using the last downloaded catalogue."),
                level=Qgis.MessageLevel.Info,
            )

        if not token:
            self.warn(
                self.tr("Dataforsyningen"),
                self.tr("No key set, so no Dataforsyningen layers are shown."),
            )
        elif access.rejected:
            self.warn(
                self.tr("Dataforsyningen"),
                self.tr("The key was refused. It may be wrong or expired."),
            )
        elif not access.reachable:
            self.warn(
                self.tr("Dataforsyningen"),
                self.tr("The key reaches none of the services in the catalogue."),
            )

        if not self.settings.value("datafordeler_apikey"):
            self.warn(
                self.tr("Dataforsyningen"),
                self.tr("No Datafordeler API-key set, so those layers are hidden."),
                level=Qgis.MessageLevel.Info,
            )

    def warn(self, title, message, level=Qgis.MessageLevel.Warning, duration=15):
        log_message(message)
        widget = self.iface.messageBar().createMessage(title, message)
        button = QPushButton(widget)
        button.setText(self.tr("Open settings"))
        button.pressed.connect(
            lambda: self.iface.showOptionsDialog(currentPage=OBJECT_NAME)
        )
        widget.layout().addWidget(button)
        self.iface.messageBar().pushWidget(widget, level=level, duration=duration)
