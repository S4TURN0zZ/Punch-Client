from unittest import TestCase
from unittest.mock import patch
import feed
import punch_account
class ContentLayout(TestCase):
    def test_independent_images(self):
        manifest={"hero":{"image":"web.png","launcher_image":"top.webp","launcher_image_mode":"contain","title":"Punch","subtitle":"Java"},
                  "news":[{"title":"Update","category":"Release","description":"Details","image":"legacy.png","image_center":"web-banner.png","image_full":"web-full.png","launcher_image_center":"launch-banner.png","launcher_image_full":"launch-full.png"}]}
        data=feed.validate(manifest)
        self.assertEqual(data["hero"]["image"],"top.webp")
        self.assertEqual(data["hero"]["image_mode"],"contain")
        self.assertEqual(data["news"][0]["image_center"],"launch-banner.png")
        self.assertEqual(data["news"][0]["image_full"],"launch-full.png")
        self.assertIn("launch-full.png",feed.files(data))
        del manifest["news"][0]["launcher_image_center"];del manifest["news"][0]["launcher_image_full"]
        manifest["news"][0]["launcherImage"]="original-launcher.png"
        self.assertEqual(feed.validate(manifest)["news"][0]["image_center"],"original-launcher.png")
        manifest["news"][0]["launcherImage"]="../invalid.png"
        with self.assertRaises(Exception):feed.validate(manifest)
    def test_official_account_endpoint(self):
        with patch.object(punch_account,"load_token",return_value=""),patch.object(punch_account,"read",return_value={"origin":"https://example.com"}):
            a=punch_account.Account()
            self.assertEqual(a.base,"https://punchclient.redhosting.xyz")
            self.assertFalse(hasattr(a,"set_origin"))
