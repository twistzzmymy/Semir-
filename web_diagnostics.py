"""Opt-in, bounded, read-only diagnostics on the browser worker thread."""
import json,re,zipfile,io,os,tempfile,uuid
from pathlib import Path
from datetime import datetime
from urllib.parse import urlsplit,parse_qsl,urlencode
KEYS={'campaignid','signrecordid','unitedactivityid','processid','pucode','activityid'}
def safe_url(url):
    u=urlsplit(url)
    if u.scheme!='https' or u.hostname!='myseller.taobao.com':return ''
    return 'https://myseller.taobao.com'+re.sub(r'[^/a-zA-Z0-9_.-]','_',u.path)+'?'+urlencode([(k,v) for k,v in parse_qsl(u.query) if k.lower() in KEYS and re.fullmatch(r'[\w-]{1,80}',v)])
def shape(v,depth=0):
    if depth>7:return '…'
    if isinstance(v,dict):return {k:shape(x,depth+1) for k,x in list(v.items())[:80] if re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]{0,60}',k) and not re.search('token|cookie|password|secret|auth|session|phone|email|address|nick',k,re.I)}
    if isinstance(v,list):return [shape(v[0],depth+1)] if v else []
    return type(v).__name__
JS=r'''() => Array.from(document.querySelectorAll('a,button,[role=button],th,td,[role=tab],h1,h2,h3,label')).filter(e=>e.getClientRects().length).slice(0,600).map(e=>({tag:e.tagName,role:e.getAttribute('role'),classes:Array.from(e.classList).slice(0,6),text:(e.innerText||'').trim().slice(0,180),href:e.tagName==='A'?e.href:'',parents:[e.parentElement,e.parentElement?.parentElement,e.parentElement?.parentElement?.parentElement].filter(Boolean).map(p=>({tag:p.tagName,classes:Array.from(p.classList).slice(0,6)}))}))'''
class Diagnostics:
    def __init__(self,b):
        self.b=b;self.active=False;self.events=[];self.status='尚未开始';self.path='';self.ctx=None;self.session='';self.backup=b.app.root/'diagnostics';self.backup.mkdir(parents=True,exist_ok=True)
        self.restore_latest()
    def restore_latest(self):
        for p in sorted(self.backup.glob('*.jsonl'),reverse=True):
            try:
                self.load(p.stem);return
            except (OSError,ValueError):continue
    def load(self,session):
        if self.active:raise ValueError('请先结束记录')
        if not re.fullmatch(r'[0-9_]+',session):raise ValueError('无效记录编号')
        rows=[]
        for line in (self.backup/(session+'.jsonl')).read_text('utf-8').splitlines():
            try:rows.append(json.loads(line))
            except ValueError:continue
        self.events=rows;self.session=session;self.path='';self.status=f'已恢复 {len(rows)} 条记录，可重新导出'
    def append(self,item):
        self.events.append(item)
        try:
            with (self.backup/(self.session+'.jsonl')).open('a',encoding='utf-8') as f:
                f.write(json.dumps(item,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
        except OSError as e:self.status='备份失败，内存记录仍保留：'+str(e)
    def response(self,r):
        if not self.active or len(self.events)>=1500:return
        try:
            url=safe_url(r.url)
            if not url or r.request.resource_type not in ('xhr','fetch'):return
            item=dict(type='response',url=url,status=r.status,method=r.request.method)
            if 'json' in r.headers.get('content-type','') and 0<int(r.headers.get('content-length','0'))<=1000000:item['schema']=shape(r.json())
            self.append(item)
        except Exception:pass
    def start(self):
        if self.active:raise ValueError('已在记录')
        self.b.chrome.start();self.ctx=self.b.context;self.session=datetime.now().strftime('%Y%m%d_%H%M%S_%f');self.events=[];self.path='';self.active=True;self.ctx.on('response',self.response);self.status='记录中，请正常操作千牛并逐页采集'
    def capture(self):
        if not self.active:raise ValueError('请先开始记录')
        if self.b.context is not self.ctx:raise ValueError('浏览器已关闭，请结束记录')
        n=0
        for p in self.ctx.pages:
            for f in p.frames:
                url=safe_url(f.url)
                if not url:continue
                try:
                    rows=f.evaluate(JS)
                    for r in rows:
                        r['href']=safe_url(r['href']);r['text']=re.sub(r'(?<!\d)\d{11,}(?!\d)','[数字已遮盖]',r['text'])
                    if len(self.events)<1500:self.append(dict(type='snapshot',url=url,elements=rows));n+=1
                except Exception:continue
        self.status=f'已采集 {n} 个页面或框架；累计 {len(self.events)} 条记录'
    def stop(self):
        if self.active:
            self.active=False
            try:self.ctx.remove_listener('response',self.response)
            except Exception:pass
            self.ctx=None
        self.export()
    def package(self):
        if not self.events:raise ValueError('没有可导出的诊断记录')
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('diagnostics.json',json.dumps(self.events,ensure_ascii=False,indent=2))
            z.writestr('README.txt','仅记录千牛页面可见元素及部分JSON接口字段类型；不含请求头、Cookie、请求正文。页面文字仍可能含业务信息，分享前请检查。')
        return out.getvalue()
    def export(self,folder=None):
        data=self.package();self.path=''
        folder=Path(folder or self.b.app.folder('reports')).resolve()
        folder.mkdir(parents=True,exist_ok=True)
        p=folder/('千牛诊断_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.zip')
        fd,tmp=tempfile.mkstemp(dir=folder,suffix='.tmp')
        try:
            with os.fdopen(fd,'wb') as f:f.write(data);f.flush();os.fsync(f.fileno())
            os.replace(tmp,p)
            if p.stat().st_size!=len(data):raise OSError('文件大小不一致')
            with zipfile.ZipFile(p) as z:
                if z.testzip() or 'diagnostics.json' not in z.namelist():raise OSError('ZIP校验失败')
            self.path=str(p);self.status=f'已校验保存：{p}（{len(data)} 字节）'
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
