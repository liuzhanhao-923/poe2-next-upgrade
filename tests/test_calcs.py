"""Offline checks for the transition from public warm-up to local evaluation."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from calcs import ORIGIN, isolate, public_asset, read_value

class TestCalcs(unittest.TestCase):
    def test_static_allowlist(self):
        for path in ("/_next/static/tree/a", "/_next/static/catalog/b", "/app/telos-calcs.abc"):
            self.assertTrue(public_asset(ORIGIN+path))
            for extra in ("?query=1", "#frag"):
                self.assertFalse(public_asset(ORIGIN+path+extra))
            self.assertFalse(public_asset(ORIGIN+".invalid"+path))
        self.assertFalse(public_asset(ORIGIN+"/api/builds"))

    def test_only_exact_cached_get_offline(self):
        ctx, response = Mock(), Mock()
        response.body.return_value = b"public"
        response.headers = {"content-type":"application/json"}
        url = ORIGIN+"/_next/static/tree/a"
        isolate(ctx,{url:response},Mock(),Mock())
        ctx.set_offline.assert_called_once_with(True)
        offline = ctx.route.call_args.args[1]
        for method,path in [("GET",url),("POST",url),("GET",url+"b"),("GET",url+"?other")]:
            route=Mock()
            route.request.method,route.request.url=method,path
            offline(route)
            if method=="GET" and path==url:
                route.fulfill.assert_called_once_with(status=200,content_type="application/json",body=b"public")
            else:
                route.abort.assert_called_once()
            route.continue_.assert_not_called()
        ctx.request.get.assert_not_called()

    def test_numeric_panel(self):
        self.assertIsNone(read_value("Skill Average Hit\nLoading","Skill Average Hit"))
        self.assertEqual(read_value("Skill Average Hit\n▲ 5\n(+1%)\n1,234.5","Skill Average Hit"),1234.5)
