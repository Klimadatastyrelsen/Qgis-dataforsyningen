# -*- coding: utf-8 -*-
import re
from urllib.parse import parse_qs, urlparse

from qgis.PyQt.QtXml import QDomDocument

# wfs and vector tile sources carry the endpoint as a quoted provider key, not a query pair
_QUOTED_URL = re.compile(r"url='([^']+)'")


def normalize_path(url):
    """The path the gateway authorizes on: no host, query, template tail or outer slashes."""
    path = urlparse(url).path
    # a tile template's {z}/{y}/{x} tail is not part of any granted path
    return path.split("{")[0].strip("/").lower()


def source_url(source):
    match = _QUOTED_URL.search(source)
    if match:
        return match.group(1)
    return parse_qs(source).get("url", [None])[0]


class Catalogue(object):
    """A QGIS layer definition file read as groups of selectable layers."""

    def __init__(self, xml):
        self.doc = QDomDocument()
        result = self.doc.setContent(xml)
        # pyqt answers (ok, message, line, column), and that tuple is always truthy
        if isinstance(result, tuple):
            ok, detail = result[0], result[1]
        else:
            ok, detail = bool(result), ""
        if not ok:
            raise ValueError("the catalogue is not valid XML: " + detail)

    def groups(self):
        result = []
        nodes = self.doc.elementsByTagName("layer-tree-group")
        for i in range(nodes.count()):
            group = nodes.at(i).toElement()
            name = group.attribute("name")
            if not name:
                continue
            layers = self._group_layers(group)
            if layers:
                result.append({"name": name, "layers": layers})
        return result

    def _group_layers(self, group):
        layers = []
        children = group.childNodes()
        for i in range(children.count()):
            node = children.at(i)
            if node.nodeName() != "layer-tree-layer":
                continue
            element = node.toElement()
            url = source_url(element.attribute("source"))
            if not url:
                continue
            layers.append(
                {
                    "name": element.attribute("name"),
                    "id": element.attribute("id"),
                    "host": urlparse(url).netloc.lower(),
                    "path": normalize_path(url),
                }
            )
        return layers

    def maplayer_node(self, layer_id):
        nodes = self.doc.documentElement().elementsByTagName("maplayer")
        for i in range(nodes.count()):
            node = nodes.at(i)
            id_node = node.namedItem("id")
            if id_node.isNull():
                continue
            if id_node.firstChild().toText().data() == layer_id:
                return node
        return None
