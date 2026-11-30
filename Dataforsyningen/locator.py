# -*- coding: utf-8 -*-
from qgis.core import QgsLocatorFilter, QgsLocatorResult


class LayerLocatorFilter(QgsLocatorFilter):
    """Finds catalogue layers from the QGIS locator bar."""

    def __init__(self, entries=None):
        super(LayerLocatorFilter, self).__init__()
        # clones share the list, so a reload is visible to every clone at once
        self.entries = [] if entries is None else entries

    def set_entries(self, entries):
        self.entries[:] = entries

    def clone(self):
        return LayerLocatorFilter(entries=self.entries)

    def name(self):
        return "dataforsyningen"

    def displayName(self):
        return self.tr("Dataforsyningen")

    def prefix(self):
        return "dataforsyningen"

    def priority(self):
        return QgsLocatorFilter.Priority.Low

    def flags(self):
        return QgsLocatorFilter.Flag.FlagFast

    def fetchResults(self, query, context, feedback):
        terms = query.lower().split()
        if not terms:
            return
        for index, entry in enumerate(self.entries):
            if all(term in entry["haystack"] for term in terms):
                result = QgsLocatorResult()
                result.filter = self
                result.displayString = "{} ({}, Dataforsyningen)".format(
                    entry["name"], entry["category"]
                )
                result.userData = index
                self.resultFetched.emit(result)

    def triggerResult(self, result):
        self.entries[result.userData]["action"].trigger()
