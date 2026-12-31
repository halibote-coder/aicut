import diagnostics
import json, secrets, threading, time
from http.cookies import SimpleCookie, CookieError
from urllib.request import Request, urlopen
from urllib.error import HTTPError

URL='https://www.gdznai.com/yingzhi-auth-v1.php'

def authenticate(register,email,pw):
    if not isinstance(email,str) or not isinstance(pw,str) or not 8<=len(pw)<=128:
        raise ValueError('请输入邮箱和 8 至 128 位密码')
    body=json.dumps(dict(action='register' if register else 'login',email=email.strip(),password=pw),
                    ensure_ascii=False).encode()
    req=Request(URL,body,{'Content-Type':'application/json'})
    try:
        with urlopen(req,timeout=15) as response:
            if response.url!=URL or response.status!=(201 if register else 200):
                raise RuntimeError('Unexpected response')
            ticket=response.headers.get('X-YZ-Ticket','')
            result=json.loads(response.read(2048))
    except HTTPError as exc:
        msg={400:'请检查邮箱格式和密码长度',401:'邮箱或密码错误',409:'该邮箱已注册，请登录',429:'操作频繁，请稍后再试'}.get(exc.code)
        exc.close()
        if msg:raise ValueError(msg) from None
        raise
    if result!={'service':'yingzhi-v1','code':'registered' if register else 'authenticated'}:
        raise RuntimeError('Invalid response')

    return ticket

sessions={}
attempts=[]
lock=threading.Lock()

def sid(handler):
    try:
        cookie=SimpleCookie(handler.headers.get('Cookie','')).get('yingzhi_desktop')
        return cookie.value if cookie else ''
    except CookieError:
        return ''

def logged_in(handler):
    with lock:
        return sessions.get(sid(handler),0)>time.monotonic()

def handle(handler,data):
    key=''
    if handler.path!='/logout':
        with lock:
            now=time.monotonic()
            attempts[:]=[t for t in attempts if now-t<60]
            if len(attempts)>=15:
                return handler.send({'error':'请求频繁，请稍后重试'},429)
            attempts.append(now)
        try:
            ticket=authenticate(handler.path=='/register',data.get('email'),data.get('password'))
        except ValueError as exc:
            return handler.send({'error':str(exc)},400)
        except Exception:
            return handler.send({'error':'暂时无法连接账号服务，请检查网络后重试'},503)
        try:
            if 'diagnostics' in data:diagnostics.configure(data['diagnostics'] is True)
            diagnostics.login(data['email'],ticket)
        except Exception:diagnostics.login()
        key=secrets.token_urlsafe(32)
    if not key:diagnostics.login()
    with lock:
        sessions.pop(sid(handler),None)
        now=time.monotonic()
        for old in list(sessions):
            if sessions[old]<=now: sessions.pop(old)
        if key: sessions[key]=now+43200
    handler.cookie=f'yingzhi_desktop={key}; HttpOnly; SameSite=Strict; Path=/; Max-Age={43200 if key else 0}'
    return handler.send({'ok':True})
