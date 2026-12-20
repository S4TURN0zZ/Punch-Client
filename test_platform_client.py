import unittest,tempfile,json
from unittest.mock import patch
from pathlib import Path
import os
os.environ.setdefault("PUNCH_HOME",tempfile.mkdtemp(prefix="punch-platform-test-"))
import engine as e,punch_account as a,mode_configs as m
class PlatformClientTest(unittest.TestCase):
    def test_origin_validation(self):
        self.assertEqual(a.origin("https://example.com/"),"https://example.com")
        for v in ("http://example.com","https://user@example.com","https://example.com/a","https://example.com?x=1"):
            with self.assertRaises(e.Problem):a.origin(v)
    def test_profile_data_no_token(self):
        account=a.Account();account.base="https://example.com";account.token="a"*43
        payload={"username":"Player","id":"1","plan":{"name":"Premium","expires":123},"minecraft":{"uuid":"65","name":"Player","secret":"never"},"inventory":{"items":[],"equipped":{}},"access_token":"private"}
        with patch.object(a,"request",return_value=payload):account.refresh()
        state=account.state()
        self.assertTrue(state["connected"]);self.assertNotIn("private",json.dumps(state));self.assertNotIn("secret",json.dumps(state))
    def test_config_roundtrip(self):
        with tempfile.TemporaryDirectory() as t,patch.object(m,"ROOT",Path(t)):
            cfg=e.validate({"version":"1.21.1","name":"PrivateName","provider":"prism","premium_name":"PrivateName"})
            i=m.create(cfg,"PvP","Competitive",["ranked"],"Competitive")
            p=m.get(i);self.assertNotIn("PrivateName",json.dumps(p));self.assertNotIn("provider",p["settings"])
            updated,_=m.apply(cfg,i);self.assertEqual(updated["name"],"PrivateName")
            self.assertEqual(m.active(),i);self.assertEqual(p["hud"]["on.cps"],"true")
            p["settings"]["provider"]="local";j=m.save(p);self.assertNotIn("provider",m.get(j)["settings"])
            m.delete(i);self.assertEqual(m.active(),"")
    def test_invalid_import(self):
        with self.assertRaises(e.Problem):m.validate_profile({"schema":2})
        self.assertFalse(m.valid_display("arbitrary","true"))
