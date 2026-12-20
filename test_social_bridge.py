import unittest,tempfile,time,json,threading
from pathlib import Path
from unittest.mock import patch
from social_bridge import SocialBridge
class Account:
    base='https://punchclient.redhosting.xyz'
    def __init__(self):
        self.lock=threading.RLock();self.token='test';self.social={'enabled':True,'minecraft_linked':True}
class Bridge(unittest.TestCase):
    def test_privacy_and_expiry(self):
        with tempfile.TemporaryDirectory() as tmp:
            game=Path(tmp);p=game/'config';p.mkdir();uid='a'*32
            (p/'punch-social-request.json').write_text(json.dumps(dict(uuid=uid,active=True,time=int(time.time()),players=[uid])))
            a=Account();b=SocialBridge(a)
            with patch('social_bridge.request',return_value=dict(players=[uid],ttl=45)) as req:
                b.poll(game,'local');req.assert_not_called()
                b.poll(game,'prism');self.assertEqual(req.call_count,1)
                data=json.loads((p/'punch-social-display.json').read_text());self.assertEqual(data['players'],[uid]);self.assertNotIn('test',str(data))
                a.social['enabled']=False;b.poll(game,'prism');self.assertFalse((p/'punch-social-display.json').exists());self.assertFalse(req.call_args.args[2]['active'])

    def test_logged_out_during_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            game=Path(tmp);p=game/'config';p.mkdir();uid='b'*32
            (p/'punch-social-request.json').write_text(json.dumps(dict(uuid=uid,active=True,time=int(time.time()),players=[uid])))
            a=Account();b=SocialBridge(a)
            def reply(*args,**kwargs):
                a.token=''
                return dict(players=[uid],ttl=45)
            with patch('social_bridge.request',side_effect=reply):
                b.poll(game,'prism')
                self.assertFalse((p/'punch-social-display.json').exists())
