# -*- coding: utf-8 -*-
import re
from urllib.parse import parse_qs, urlparse

from qgis.PyQt.QtXml import QDomDocument

# wfs og vector tiles har adressen som citeret provider-nøgle, ikke et query-par
_QUOTED_URL = re.compile(r"url='([^']+)'")


def normalize_path(url):
    """Stien gatewayen giver adgang på: uden vært, query, skabelonhale og skråstreger."""
    path = urlparse(url).path
    # en tile-skabelons {z}/{y}/{x}-hale er ikke del af nogen adgang
    return path.split("{")[0].strip("/").lower()


def source_url(source):
    match = _QUOTED_URL.search(source)
    if match:
        return match.group(1)
    return parse_qs(source).get("url", [None])[0]


class Catalogue(object):
    """En qgis-lagdefinition læst som grupper af valgbare lag."""

    def __init__(self, xml):
        self.doc = QDomDocument()
        result = self.doc.setContent(xml)
        # pyqt svarer (ok, besked, linje, kolonne), og den tuple er altid sand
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
