"""Local core bridge with expiring displays; never writes web credentials to game directories."""
import json,time,re,threading,math
from engine import write
from punch_account import request
HEX=re.compile(r'[0-9a-f]{32}')
class SocialBridge:
    def __init__(self,account):self.account=account;self.last=None
    def clear(self):
        previous=self.last;self.last=None
        if not previous:return
        path,token=previous
        try:(path/'punch-social-display.json').unlink(missing_ok=True)
        except OSError:pass
        try:request(self.account.base,'/api/v1/social/presence',{'active':False},token)
        except Exception:pass
    def poll(self,game,provider):
        with self.account.lock:token=self.account.token;enabled=self.account.social.get('enabled') is True;linked=self.account.social.get('minecraft_linked') is True
        if not game or provider!='prism' or not token or not enabled or not linked:
            self.clear();return
        path=game/'config'
        if self.last and self.last!=(path,token):self.clear()
        try:
            f=path/'punch-social-request.json'
            if f.stat().st_size>32768:raise ValueError()
            data=json.loads(f.read_text(encoding='utf-8'));now=int(time.time())
            if data.get('active') is not True or not 0<=now-int(data.get('time',0))<=12:raise ValueError()
            uid=data.get('uuid');players=data.get('players')
            if not isinstance(uid,str) or not HEX.fullmatch(uid) or not isinstance(players,list) or len(players)>250 or not all(isinstance(x,str) and HEX.fullmatch(x) for x in players):raise ValueError()
        except (OSError,ValueError,TypeError):self.clear();return
        self.last=(path,token)
        try:
            result=request(self.account.base,'/api/v1/social/presence',{'active':True,'uuid':uid,'players':players},token)
            ttl=result.get('ttl',0);matches=result.get('players',[])
            if type(ttl)!=int or not 0<ttl<=45 or not isinstance(matches,list) or not all(isinstance(x,str) and x in set(players)|{uid} for x in matches):raise ValueError()
            with self.account.lock:
                if token!=self.account.token or self.account.social.get('enabled') is not True or self.account.social.get('minecraft_linked') is not True:raise ValueError()
                shapes={}
                appearance=result.get("appearances",{})
                if isinstance(appearance,dict):
                    for mid,parts in list(appearance.items())[:16]:
                        if mid not in matches or not isinstance(parts,list):continue
                        clean=[]
                        for p in parts[:64]:
                            if not isinstance(p,dict) or set(p)!={"origin","size","color"}:continue
                            def vec(v,lo,hi):return isinstance(v,list) and len(v)==3 and all(type(n) in (float,int) and math.isfinite(n) and lo<=n<=hi for n in v)
                            if vec(p["origin"],-40,40) and vec(p["size"],.1,40) and all(abs(a+b)<=72 for a,b in zip(p["origin"],p["size"])) and isinstance(p["color"],str) and re.fullmatch(r"#[0-9a-fA-F]{6}",p["color"]):clean.append(p)
                        if clean:shapes[mid]=clean
                write(path/'punch-social-display.json',{'uuid':uid,'players':matches[:251],'expires':now+ttl,'appearances':shapes})
        except Exception:
            # Do not show stale badges if web validation fails.
            try:(path/'punch-social-display.json').unlink(missing_ok=True)
            except OSError:pass
    def run(self,stop,active,instance):
        try:
            while not stop.is_set():
                try:
                    game=active();self.poll(instance(game) if game else None,game.get('provider') if game else None)
                except Exception:self.clear()
                stop.wait(8)
        finally:self.clear()
