# -*- coding: utf-8 -*-
import os

from qgis.gui import QgsOptionsPageWidget, QgsOptionsWidgetFactory
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)

from .settings import (
    DATAFORDELER_URL,
    KEYS_URL,
    LEGACY_KEYS_URL,
    REGISTER_URL,
)

OBJECT_NAME = "dataforsyningenOptions"


def _links(html):
    label = QLabel(html)
    label.setOpenExternalLinks(True)
    label.setWordWrap(True)
    return label


class OptionsPageFactory(QgsOptionsWidgetFactory):
    def __init__(self, settings):
        super(OptionsPageFactory, self).__init__()
        self.settings = settings

    def icon(self):
        return QIcon(
            os.path.join(os.path.dirname(__file__), "images", "icon_settings.png")
        )

    def createWidget(self, parent):
        return OptionsPage(parent, self.settings)


class OptionsPage(QgsOptionsPageWidget):
    def __init__(self, parent, settings):
        super(OptionsPage, self).__init__(parent)
        self.settings = settings
        self.setObjectName(OBJECT_NAME)

        self.token = QLineEdit(settings.value("dataforsyningen_token"))
        self.token.setPlaceholderText(self.tr("Paste your Dataforsyningen key"))
        self.apikey = QLineEdit(settings.value("datafordeler_apikey"))
        self.apikey.setPlaceholderText(self.tr("Paste your Datafordeler API-key"))
        self.use_custom_file = QCheckBox(
            self.tr("Extend the menu with layers from a qlr-file")
        )
        self.use_custom_file.setChecked(settings.value("use_custom_file"))
        self.custom_qlr_file = QLineEdit(settings.value("custom_qlr_file"))
        self.browse = QPushButton(self.tr("Select qlr-file"))
        self.only_background = QCheckBox(
            self.tr("Show only the background maps from Dataforsyningen")
        )
        self.only_background.setChecked(settings.value("only_background"))

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._key_group())
        layout.addWidget(self._apikey_group())
        layout.addWidget(self._custom_file_group())
        layout.addStretch()
        self.setLayout(layout)

        self.browse.clicked.connect(self.browse_for_file)
        self.use_custom_file.toggled.connect(self.custom_file_toggled)
        self.custom_file_toggled(self.use_custom_file.isChecked())

    def _key_group(self):
        group = QGroupBox(self.tr("Dataforsyningen key"))
        layout = QVBoxLayout()
        layout.addWidget(self.token)
        layout.addWidget(
            _links(
                self.tr(
                    '<a href="{keys}">Create a key or see your keys</a> in '
                    'Brugerstyringen. No account yet? <a href="{register}">Create '
                    "one</a>. Had a token from the old Brugerstyring? "
                    '<a href="{legacy}">Claim it here</a>.'
                ).format(keys=KEYS_URL, register=REGISTER_URL, legacy=LEGACY_KEYS_URL)
            )
        )
        group.setLayout(layout)
        return group

    def _apikey_group(self):
        group = QGroupBox(self.tr("Datafordeler API-key"))
        layout = QVBoxLayout()
        layout.addWidget(self.apikey)
        layout.addWidget(
            _links(
                self.tr('Get an API-key at <a href="{url}">{url}</a>.').format(
                    url=DATAFORDELER_URL
                )
            )
        )
        group.setLayout(layout)
        return group

    def _custom_file_group(self):
        group = QGroupBox(self.tr("Your own layers"))
        layout = QVBoxLayout()
        layout.addWidget(self.use_custom_file)
        file_row = QHBoxLayout()
        file_row.addWidget(self.custom_qlr_file)
        file_row.addWidget(self.browse)
        layout.addLayout(file_row)
        layout.addWidget(self.only_background)
        group.setLayout(layout)
        return group

    def custom_file_toggled(self, checked):
        self.custom_qlr_file.setEnabled(checked)
        self.browse.setEnabled(checked)
        self.only_background.setEnabled(checked)

    def browse_for_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self, self.tr("Select qlr-file"), self.custom_qlr_file.text(), "Qlr (*.qlr)"
        )
        if path:
            self.custom_qlr_file.setText(path)

    def apply(self):
        self.settings.set_value("dataforsyningen_token", self.token.text().strip())
        self.settings.set_value("datafordeler_apikey", self.apikey.text().strip())
        self.settings.set_value("use_custom_file", self.use_custom_file.isChecked())
        self.settings.set_value("custom_qlr_file", self.custom_qlr_file.text())
        self.settings.set_value("only_background", self.only_background.isChecked())
        self.settings.emit_updated()
