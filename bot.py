"""Outbound deliveries and incoming DingTalk Stream callbacks."""
import time, re, json, threading, secrets, hmac, base64, hashlib
from urllib.parse import urlsplit
from datetime import datetime
def stamp():return datetime.now().strftime('%Y-%m-%d %H:%M:%S')
def tag():return secrets.token_hex(5).upper()
class Bot:
    def __init__(self,db,lock,keys):
        self.db,self.lock,self.keys=db,lock,keys
        self.pin=secrets.token_hex(3).upper()
        self.candidate=None
        self.session={}
        self.note='未配置应用' if not keys else '等待 Stream 回调验证'
        self.client=None
        self.token=None
        self.token_lock=threading.Lock()
        db.executescript('''
        CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,batch TEXT UNIQUE,filepath TEXT,name TEXT,n INTEGER,grp TEXT,staff TEXT,stage TEXT,updated TEXT,reason TEXT DEFAULT '',notice TEXT DEFAULT '',msg TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS binding(id INTEGER PRIMARY KEY,grp TEXT,staff TEXT,title TEXT,nick TEXT,enabled INTEGER);
        UPDATE jobs SET stage='发送待核查' WHERE stage='发送中';
        ''')
    def binding(self):
        b=self.db.execute('select * from binding where id=1').fetchone()
        return dict(b) if b else {}
    def bind(self,token):
        with self.lock:
            c=self.candidate
            if not c or c['token']!=token:raise ValueError('候选信息已变更，请重新核对')
            self.db.execute('replace into binding values(1,?,?,?,?,0)',tuple(c[k] for k in ('grp','staff','title','nick')))
            self.candidate=None
            self.pin=secrets.token_hex(3).upper()
    def listen(self):
        if not self.keys:return
        import asyncio
        asyncio.set_event_loop(asyncio.new_event_loop())
        import dingtalk_stream as ds
        bot=self
        class Handler(ds.ChatbotHandler):
            async def process(self,callback):
                bot.receive(callback.data)
                return ds.AckMessage.STATUS_OK,'OK'
        try:
            client=ds.DingTalkStreamClient(ds.Credential(self.keys['key'],self.keys['secret']))
            self.client=client
            client.register_callback_handler(ds.ChatbotMessage.TOPIC,Handler())
            client.start_forever()
        except Exception:self.note='监听停止，请检查应用配置并重启'
    def receive(self,d):
        if not isinstance(d,dict) or str(d.get('conversationType'))!='2' or d.get('msgtype')!='text' or d.get('isInAtList') is not True:return False
        if d.get('robotCode')!=self.keys['robot']:return False
        if d.get('chatbotCorpId') and d.get('senderCorpId')!=d['chatbotCorpId']:return False
        grp,staff,mid=d.get('conversationId'),d.get('senderStaffId'),d.get('msgId')
        if not all(isinstance(x,str) and x for x in (grp,staff,mid)):return False
        content=str((d.get('text') or {}).get('content','')).strip()
        with self.lock:
            self.note='最近收到群消息 '+stamp()
            if content=='绑定 '+self.pin:
                self.candidate=dict(grp=grp,staff=staff,nick=str(d.get('senderNick') or staff),title=str(d.get('conversationTitle') or grp),token=tag())
            elif grp!=self.binding().get('grp') and not self.db.execute('select 1 from jobs where grp=? and staff=?',(grp,staff)).fetchone():return False
            url=d.get('sessionWebhook') or ''
            if url.startswith('https://oapi.dingtalk.com/robot/sendBySession?'):
                self.session[grp]=(url,int(d.get('sessionWebhookExpiredTime') or 0))
            m=re.fullmatch(r'(通过|驳回)\s+([0-9A-Fa-f]{10})(?:\s+(.{1,300}))?',content)
            if not m or (m[1]=='通过' and m[3]):return False
            state='已复核' if m[1]=='通过' else '已驳回'
            q=self.db.execute("update or ignore jobs set stage=?,reason=?,updated=?,msg=? where batch=? and grp=? and staff=? and stage='待复核'",(state,m[3] or '',stamp(),mid,m[2].upper(),grp,staff))
            return q.rowcount==1
    def request(self,url,**kw):
        import httpx
        response=httpx.post(url,timeout=40,**kw)
        response.raise_for_status()
        data=response.json()
        if data.get('errcode',0)!=0 or data.get('code') not in (None,'OK',0):raise RuntimeError('钉钉接口拒绝')
        return data
    def access(self):
        with self.token_lock:
            if not self.token or self.token[1]<time.time():
                result=self.request('https://api.dingtalk.com/v1.0/oauth2/accessToken',json={'appKey':self.keys['key'],'appSecret':self.keys['secret']})
                self.token=(result['accessToken'],time.time()+int(result.get('expireIn',7200))-120)
            return self.token[0]
    def send(self,grp,key,body,staff=None):
        msg=dict(robotCode=self.keys['robot'],msgKey=key,msgParam=json.dumps(body,ensure_ascii=False))
        api='groupMessages/send'
        if staff:msg['userIds']=[staff];api='oToMessages/batchSend'
        else:msg['openConversationId']=grp
        data=self.request('https://api.dingtalk.com/v1.0/robot/'+api,headers={'x-acs-dingtalk-access-token':self.access()},json=msg)
        if not data.get('processQueryKey') or data.get('invalidStaffIdList'):raise RuntimeError('未确认受理')
    def remind(self,j):
        staff,grp,b=j['staff'],j['grp'],j['batch']
        txt=f"报名复核 · {b}\n{j['name']} · {j['n']} 行\n请在原群 @应用机器人 回复「通过 {b}」或「驳回 {b} 原因」。"
        url,exp=self.session.get(grp,('',0))
        if exp<time.time()*1000+5000:url=''
        if not url and self.keys.get('hook') and self.keys.get('hookgroup')==grp:
            url=self.keys['hook']
            secret=self.keys.get('sign')
            if secret:
                now=str(int(time.time()*1000))
                sig=hmac.digest(secret.encode(),(now+'\n'+secret).encode(),hashlib.sha256)
                from urllib.parse import quote_plus
                url+='&timestamp='+now+'&sign='+quote_plus(base64.b64encode(sig))
        if url:
            try:
                data=self.request(url,json={'msgtype':'text','text':{'content':'@'+staff+' '+txt},'at':{'atUserIds':[staff],'isAtAll':False}})
                if data.get('errcode')==0:return '群内 @ 请求已受理'
            except Exception:pass
        self.send(grp,'sampleText',{'content':txt})
        try:
            self.send(grp,'sampleText',{'content':txt},staff)
            return '群 @ 不可用，已请求群通知和单聊提醒'
        except Exception:return '群 @ 不可用，已请求普通群通知，请人工提醒'
    def deliver(self,id):
        with self.lock:
            j=self.db.execute('select * from jobs where id=?',(id,)).fetchone()
            if not j or j['stage']!='已排队':return
            self.db.execute("update jobs set stage='发送中' where id=?",(id,))
        step='认证或上传失败，可重试'
        try:
            with open(j['filepath'],'rb') as f:
                result=self.request('https://oapi.dingtalk.com/media/upload',params={'access_token':self.access(),'type':'file'},files={'media':(j['name'],f,'application/octet-stream')})
            media=result['media_id']
            step='发送待核查'
            self.send(j['grp'],'sampleFile',dict(mediaId=media,fileName=j['name'],fileType='xlsx'))
            with self.lock:self.db.execute("update jobs set stage='待复核',updated=?,notice='文件已受理，正在提醒' where id=?",(stamp(),id))
        except Exception:
            with self.lock:self.db.execute('update jobs set stage=?,updated=? where id=?',(step,stamp(),id))
            return
        self.notify(j)
    def notify(self,j):
        try:note=self.remind(j)
        except Exception:note='文件已受理，提醒失败，请重新提醒'
        with self.lock:self.db.execute('update jobs set notice=? where id=?',(note,j['id']))
