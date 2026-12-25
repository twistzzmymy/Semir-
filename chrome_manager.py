"""Single worker-owned Chrome lifecycle; never automate authentication."""
import time, json, urllib.request, logging
from pathlib import Path
from urllib.parse import urlsplit
import maij

class ChromeManager:
    def __init__(self,owner):
        self.owner=owner
        self.state='尚未启动'
        self.external=False
        self.tabs=[]
        self.connection=None
        self.generation=0
        self.wanted=False
        self.retry_at=0
        self.retries=0
        self.port_state="未检测"
    def profile(self):
        return Path(self.owner.app.get('chrome_profile') or self.owner.app.root/'Chrome')
    def config(self):
        return {'mode':'external','port':int((self.owner.app.get('chrome_cdp') or {}).get('port',9222))}
    def snapshot(self):
        self.tabs=[]
        if self.owner.context:
            for p in self.owner.context.pages:
                u=urlsplit(p.url)
                self.tabs.append({'host':u.hostname or '', 'path':u.path[:150]})
    def adopt(self,k,host):
        b=self.owner
        candidates=[p for p in b.context.pages if not p.is_closed() and urlsplit(p.url).hostname==host and p not in b.assigned]
        if len(candidates)>1:raise ValueError('存在多个同平台标签页，请保留目标页面后重试')
        if candidates:
            p=candidates[0];b.pages[k]=p;b.assigned.add(p)
            p.on('download',lambda d:b.download(k,d) if b.pages.get(k) is p else None)
            return p
    def probe(self):
        port=self.config()["port"]
        try:
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{port}/json/version",timeout=2) as r:
                data=json.load(r)
            u=urlsplit(data.get("webSocketDebuggerUrl",""))
            if u.scheme!="ws" or u.hostname!="127.0.0.1" or u.port!=port:raise ValueError("调试地址不匹配")
            self.port_state="正常"
        except Exception as e:
            self.port_state="不可用："+type(e).__name__;raise ValueError("Chrome 调试端口不可用，请检查独立浏览器") from e
    def start(self):
        b=self.owner
        self.wanted=True
        if b.context is not None and self.connection and self.connection.is_connected():return
        if b.pw is not None:self.stop(preserve=True)
        self.probe()
        self.generation+=1
        generation=self.generation
        if b.pw is None:
            from playwright.sync_api import sync_playwright
            b.pw=sync_playwright().start()
        self.state='正在启动'
        try:
            self.external=True
            port=self.config()['port']
            if not 1024<=port<=65535:raise ValueError('端口无效')
            self.connection=b.pw.chromium.connect_over_cdp(f'http://127.0.0.1:{port}',timeout=10000)
            if len(self.connection.contexts)!=1:raise ValueError('需要一个默认浏览器上下文')
            b.context=self.connection.contexts[0]
            self.connection.on('disconnected',lambda *_:self.closed(generation))
            b.context.on('page',b.watch_new_page)
            for p in b.context.pages:b.watch_new_page(p)
            b.context.on('close',lambda *_:self.closed(generation))
            self.state='已连接';self.retries=0
            self.snapshot()
        except Exception:
            self.stop(preserve=True);self.state='连接失败，请检查本机端口及后台日志';raise
    def closed(self,generation=None):
        if generation is not None and generation!=self.generation:return
        b=self.owner;b.context=None;self.tabs=[];b.pages.clear();b.assigned.clear()
        b.watching=None
        for k in b.hint:b.hint[k]='连接已断开'
        if b.diag.active:
            b.diag.active=False;b.diag.ctx=None;b.diag.status='连接中断，已保留备份，请重新导出'
        self.state='连接已断开';self.retry_at=time.monotonic()+3
    def stop(self,preserve=False):
        b=self.owner
        if not preserve:self.wanted=False
        self.generation+=1
        pw=b.pw;b.pw=None;self.connection=None
        self.closed()
        try:
            if pw:pw.stop()
        except Exception:logging.exception('CDP transport cleanup failed')
        self.state='已断开（外部 Chrome 保留）'
    def recover(self):
        if not self.wanted or self.owner.context is not None or self.retries>=3 or time.monotonic()<self.retry_at:return
        self.retries+=1
        try:self.start()
        except Exception:
            logging.exception('CDP reconnect failed');self.retry_at=time.monotonic()+10
    def reconnect(self):
        self.stop();self.retries=0;self.start()
    def wait_maij(self,timeout=300):
        b=self.owner;end=time.monotonic()+timeout
        while time.monotonic()<end:
            if b.context is None:raise ValueError('浏览器已关闭，任务未提交')
            for p in list(b.context.pages):
                try:
                    if maij.trusted(p.url) and not b.check('mj',p) and p.get_by_text('开始导出',exact=True).first.is_visible():
                        if b.pages.get('mj') is not p:
                            b.pages['mj']=p;b.assigned.add(p);p.on('download',lambda d:b.download('mj',d) if b.pages.get('mj') is p else None)
                        return p
                except Exception:continue
            b.note('等待人工登录、滑块验证或授权；不会刷新页面（最多5分钟）')
            pages=list(b.context.pages)
            if pages:pages[0].wait_for_timeout(800)
            else:raise ValueError('登录窗口已关闭，任务未提交')
        raise ValueError('人工登录等待超时，请完成授权后重新执行；未提交新导出')
