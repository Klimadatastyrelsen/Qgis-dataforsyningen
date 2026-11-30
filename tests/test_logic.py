# -*- coding: utf-8 -*-
"""Runs against QGIS' python: PYTHONPATH=<qgis>/lib/python3.x/site-packages"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from Dataforsyningen.access import Gateway  # noqa: E402
from Dataforsyningen.catalogue import (  # noqa: E402
    apply_credentials,
    move_token_to_query,
)
from Dataforsyningen.qlr import Catalogue, normalize_path, source_url  # noqa: E402

WMS_SOURCE = (
    "contextualWMSLegend=0&crs=EPSG:25832&dpiMode=7&format=image/png"
    "&layers=Basis_kort&styles&url=https://api.dataforsyningen.dk/wms/forvaltning2"
    "?token={{df_token}}"
)
WFS_SOURCE = (
    "pagingEnabled='default' restrictToRequestBBOX='1' srsname='EPSG:25832' "
    "typename='mat_v001:lodflade_current' "
    "url='https://wfs.datafordeler.dk/MAT/MAT_WFS/1.0.0/WFS?version=2.0.0"
    "&apikey={{datafordeler_apikey}}'"
)
TILE_SOURCE = (
    "type=xyz&url=https://api.dataforsyningen.dk/rest/skaermkort_vector_tiles/v1.0"
    "/EPSG:25832/EPSG:25832:{z}/{y}/{x}?token={{df_token}}"
)

CATALOGUE_XML = """<!DOCTYPE qgis-layer-definition>
<qlr>
  <layer-tree-group name="">
    <layer-tree-group name="Baggrundskort">
      <layer-tree-layer name="Forvaltning" id="a1" source="{wms}"/>
      <layer-tree-layer name="Lodflade" id="b2" source="{wfs}"/>
    </layer-tree-group>
    <layer-tree-group name="Tom"/>
  </layer-tree-group>
  <maplayers>
    <maplayer><id>a1</id><layername>Forvaltning</layername></maplayer>
    <maplayer><id>b2</id><layername>Lodflade</layername></maplayer>
  </maplayers>
</qlr>
""".format(wms=WMS_SOURCE.replace("&", "&amp;"), wfs=WFS_SOURCE.replace("&", "&amp;"))


class TestPaths(unittest.TestCase):
    def test_strips_host_query_and_case(self):
        self.assertEqual(
            normalize_path("https://api.dataforsyningen.dk/WMS/Forvaltning2?a=1"),
            "wms/forvaltning2",
        )

    def test_stops_at_a_tile_template(self):
        self.assertEqual(
            normalize_path(source_url(TILE_SOURCE)),
            "rest/skaermkort_vector_tiles/v1.0/epsg:25832/epsg:25832:",
        )

    def test_reads_a_query_pair_url(self):
        self.assertEqual(
            source_url(WMS_SOURCE),
            "https://api.dataforsyningen.dk/wms/forvaltning2?token={{df_token}}",
        )

    def test_reads_a_quoted_provider_url(self):
        self.assertTrue(
            source_url(WFS_SOURCE).startswith("https://wfs.datafordeler.dk")
        )


class TestResolve(unittest.TestCase):
    def resolve(self, answers):
        gateway = Gateway("https://gw.example.dk", "key")
        gateway.probe = lambda path: answers[path]
        return gateway.resolve(answers.keys())

    def test_a_granted_path_is_reachable(self):
        access = self.resolve({"wms/open": 200, "wms/broken_request": 400})
        self.assertEqual(access.reachable, {"wms/open", "wms/broken_request"})
        self.assertFalse(access.rejected)

    def test_403_hides_the_path_without_refusing_the_key(self):
        access = self.resolve({"wms/open": 200, "wms/hidden": 403})
        self.assertEqual(access.reachable, {"wms/open"})
        self.assertFalse(access.rejected)
        self.assertFalse(access.allows("wms/hidden"))

    def test_401_refuses_the_key_and_hides_everything(self):
        access = self.resolve({"wms/open": 401, "wms/hidden": 401})
        self.assertTrue(access.rejected)
        self.assertFalse(access.allows("wms/open"))

    def test_no_answer_leaves_the_path_shown(self):
        access = self.resolve({"wms/open": None})
        self.assertEqual(access.unknown, {"wms/open"})
        self.assertTrue(access.allows("wms/open"))


class TestCredentials(unittest.TestCase):
    def test_substitutes_both_placeholders(self):
        text = apply_credentials("{{df_token}} and {{datafordeler_apikey}}", "K", "A")
        self.assertEqual(text, "K and A")

    def test_rewrites_a_key_baked_into_the_catalogue(self):
        baked = "url=https://wfs.datafordeler.dk/MAT?apikey=" + "x" * 97
        self.assertEqual(
            apply_credentials(baked, "K", "A"),
            "url=https://wfs.datafordeler.dk/MAT?apikey=A",
        )


class TestTokenInTheUrl(unittest.TestCase):
    def test_moves_the_header_token_onto_a_url_without_a_query(self):
        source = (
            "format=image/png&amp;http-header:token={{df_token}}&amp;"
            "url=https://api.dataforsyningen.dk/wms/forvaltning2"
        )
        self.assertEqual(
            move_token_to_query(source),
            "format=image/png&amp;url=https://api.dataforsyningen.dk"
            "/wms/forvaltning2?token={{df_token}}",
        )

    def test_keeps_an_existing_query_by_encoding_the_separator(self):
        source = (
            "type=xyz&amp;http-header:token={{df_token}}&amp;"
            "url=https://api.dataforsyningen.dk/rest/vt/v1.0?f%3Dmvt"
        )
        self.assertTrue(
            move_token_to_query(source).endswith("?f%3Dmvt%26token%3D{{df_token}}")
        )

    def test_leaves_datafordeler_urls_alone(self):
        source = "url=https://wms.datafordeler.dk/X?apikey={{datafordeler_apikey}}"
        self.assertEqual(move_token_to_query(source), source)


class TestCatalogue(unittest.TestCase):
    def setUp(self):
        self.catalogue = Catalogue(CATALOGUE_XML)

    def test_rejects_invalid_xml(self):
        with self.assertRaises(ValueError):
            Catalogue("<qlr>")

    def test_reads_named_groups_with_layers(self):
        groups = self.catalogue.groups()
        self.assertEqual([group["name"] for group in groups], ["Baggrundskort"])
        self.assertEqual(
            [layer["name"] for layer in groups[0]["layers"]],
            ["Forvaltning", "Lodflade"],
        )

    def test_keeps_host_and_path_per_layer(self):
        layers = self.catalogue.groups()[0]["layers"]
        self.assertEqual(layers[0]["host"], "api.dataforsyningen.dk")
        self.assertEqual(layers[0]["path"], "wms/forvaltning2")
        self.assertEqual(layers[1]["host"], "wfs.datafordeler.dk")

    def test_finds_a_maplayer_by_id(self):
        self.assertIsNotNone(self.catalogue.maplayer_node("b2"))
        self.assertIsNone(self.catalogue.maplayer_node("nope"))


if __name__ == "__main__":
    unittest.main()
