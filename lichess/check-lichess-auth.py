import os, requests, sys
s=requests.Session(); token=os.environ['LICHESS_BOT_TOKEN']; s.headers['Authorization']='Bearer '+token
r=s.get('https://lichess.org/api/account', timeout=20); r.raise_for_status(); p=r.json()
t=s.post('https://lichess.org/api/token/test', data=token, timeout=20); t.raise_for_status(); scopes=next(iter(t.json().values())).get('scopes','')
print('username='+p.get('username','?')); print('bot_title='+str(p.get('title')=='BOT')); print('bot_play_scope='+str('bot:play' in scopes.split(',')))
if p.get('title')!='BOT' or 'bot:play' not in scopes.split(','): sys.exit(2)
