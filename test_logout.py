import tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import prism_bridge
class Logout(unittest.TestCase):
    def test_forget_only_dedicated_account_files(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);a=root/"data";b=root/"engine";a.mkdir();b.mkdir()
            for p in (a,b):
                (p/"accounts.json").write_text("test")
                (p/"world").write_text("preserved")
            with patch.object(prism_bridge,"DATA",a),patch.object(prism_bridge,"ENGINE",b),patch.object(prism_bridge,"assert_closed"):
                prism_bridge.forget_local_accounts()
            for p in (a,b):
                self.assertFalse((p/"accounts.json").exists())
                self.assertTrue((p/"world").exists())
