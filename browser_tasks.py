import maij
from chrome_manager import ChromeManager
import json, logging
import time, queue, threading, re, secrets, shutil
from datetime import datetime,timedelta,timezone
from urllib.parse import urlsplit
from pathlib import Path
from reports import BASE,check_url,verify_file,NAMES
CHINA=timezone(timedelta(hours=8))
def now():return datetime.now(CHINA)
def today():return now().date().isoformat()

class Browser:
    def __init__(self,app):
        self.app=app
        self.chrome=ChromeManager(self)
        from web_diagnostics import Diagnostics
        self.diag=Diagnostics(self)
        self.q=queue.Queue()
        self.pages={}
        self.context=None
        self.pw=None
        self.assigned=set()
        self.todo=set()
        self.status={k:'尚未打开' for k in BASE}
        self.hint={k:'' for k in BASE}
        self.mj={}
        self.watching=None
        self.raw_seen=set()
        self.raw_stable={}
        self.resume_path=app.root/'maij-resume.json'
        self.resume_data=None
        try:
            self.resume_data=json.loads(self.resume_path.read_text('utf-8'))
        except (OSError,ValueError):pass
    def batch(self,values,submit,operator='',kind='sku'):
        if kind not in ('sku','material'):raise ValueError('未知导出类型')
        if not isinstance(operator,str) or len(operator)>120 or any(ord(x)<32 for x in operator):
            raise ValueError('请检查掌柜操作人名称')
        operator=operator.strip()
        ids=maij.ids_of(values)
        with self.app.lock:
            if 'mj' in self.todo:raise ValueError('掌柜任务正在进行，请勿重复提交')
            token=secrets.token_hex(8)
            self.todo.add('mj')
            self.mj=dict(token=token,count=len(ids),kind=kind,text='准备打开掌柜',busy=True)
            if submit:
                self.resume_data=dict(token=token,ids=ids,operator=operator,kind=kind)
                self.save_resume()
            self.watching=None
            self.status['mj']='等待浏览器'
            self.q.put(('mj',('batch',ids,submit,token,operator,kind)))
            return dict(token=token)
    def note(self,msg):
        with self.app.lock:
            self.status['mj']=msg
            self.mj['text']=msg
    def track(self,rid):
        with self.app.lock:
            self.mj['recordId']=rid
            if self.resume_data and self.resume_data.get('token')==self.mj.get('token'):
                self.resume_data['recordId']=rid;self.save_resume()
    def save_resume(self):
        tmp=self.resume_path.with_suffix('.tmp');tmp.write_text(json.dumps(self.resume_data,ensure_ascii=False),'utf-8');tmp.replace(self.resume_path)
    def resume(self,kind=None):
        with self.app.lock:
            if 'mj' in self.todo:raise ValueError('掌柜任务正在进行')
            d=self.resume_data
            if not d or not d.get('recordId') or d.get('downloaded'):raise ValueError('没有可恢复的已定位未下载记录，请在掌柜核对')
            if kind and d.get('kind','sku')!=kind:raise ValueError('最近任务类型不同，请在对应模块恢复')
            ids=maij.ids_of(d['ids']);token=d['token'];self.todo.add('mj')
            self.mj=dict(token=token,count=len(ids),recordId=d['recordId'],kind=d.get('kind','sku'),text='准备恢复下载',busy=True)
            self.q.put(('mj',('resume',ids,token,d['recordId'],d.get('operator',''),d.get('kind','sku'))))
            return dict(token=token)
    def perform_resume(self,ids,token,rid,operator,kind="sku"):
        self.execute('mj','open',dict(url=maij.URL));p=self.chrome.wait_maij()
        self.raw_seen=set(self.raw_dir().glob('*'));self.raw_stable={};self.watching=(token,ids)
        maij.resume_download(p,ids,rid,operator,self.note,self.received,kind)
    def mark_resume_done(self):
        if self.resume_data and self.resume_data.get('token')==self.mj.get('token'):
            self.resume_data['downloaded']=True;self.save_resume()
    def perform(self,ids,submit,token,operator='',kind='sku'):
        self.note('正在打开批量导出商品页')
        self.execute('mj','open',dict(url=maij.URL))
        self.watching=None
        p=self.chrome.wait_maij()
        self.note('正在填写指定商品并核对导出字段')
        self.raw_seen=set(self.raw_dir().glob("*"))
        self.raw_stable={}
        self.watching=(token,ids) if submit else None
        maij.run(p,ids,submit,self.note,self.received,operator,self.track,kind)


    def submit(self,k,action):
        if k not in BASE or action not in ('open','close','capture','run') or (k=='mj' and action not in ('open','close')):raise ValueError('未知导出任务')
        with self.app.lock:
            if k in self.todo:raise ValueError('该任务已在队列中')
            self.todo.add(k)
            self.status[k]='等待浏览器'
            self.q.put((k,action))
    def qn_submit(self,store):
        with self.app.lock:
            if 'qn' in self.todo:raise ValueError('千牛同步正在进行')
            self.todo.add('qn');self.status['qn']='等待采集';self.q.put(('qn',('qn',store)))
    def schedule(self):
        cfg=self.app.get('qn_config') or {}
        if cfg.get('auto') and cfg.get('store') and now().strftime('%H:%M')>=cfg.get('time','10:30'):
            with self.app.lock:
                if 'qn' not in self.todo and not self.app.db.execute('select 1 from schedule where k=? and d=?',('qn',today())).fetchone():
                    self.qn_submit(cfg['store']);self.app.db.execute('insert into schedule values(?,?)',('qn',today()))

        cur=now()
        for k,c in self.app.settings().items():
            if k=="mj" or not c['auto'] or cur.strftime('%H:%M')<c['time']:continue
            with self.app.lock:
                if self.app.db.execute('select 1 from schedule where k=? and d=?',(k,today())).fetchone():continue
                if k in self.todo:continue
                self.submit(k,'run')
                self.app.db.execute('insert into schedule values(?,?)',(k,today()))
    def loop(self):
        while True:
            try:self._loop()
            except Exception:
                logging.exception("Browser worker failed; restarting loop")
                self.chrome.stop();time.sleep(1)
    def _loop(self):
        tick=0
        while True:
            if time.monotonic()>tick:
                try:self.schedule()
                except Exception:logging.exception("Schedule check failed")
                tick=time.monotonic()+15
                for k,p in list(self.pages.items()):
                    if p.is_closed():
                        self.pages.pop(k,None)
                        self.hint[k]='窗口已关闭'
                    else:
                        try:self.hint[k]=self.check(k,p) or '窗口已打开'
                        except Exception:self.hint[k]='请检查窗口'
            if not self.todo:self.chrome.recover()
            if self.context:
                try:
                    self.chrome.snapshot()
                    if self.context.pages:self.context.pages[0].wait_for_timeout(250)
                except Exception:time.sleep(.3)
            try:k,action=self.q.get(timeout=.25)
            except queue.Empty:
                if self.watching and not self.mj.get("busy"):
                    try:self.received()
                    except Exception as e:self.note("下载恢复："+str(e)[:140])
                continue
            if k=='diag':
                try:getattr(self.diag,action)()
                except Exception as e:self.diag.status='诊断失败：'+str(e)[:160]
                finally:
                    with self.app.lock:self.todo.discard(k)
                continue
            if k=='chrome':
                try:
                    if action=='start':self.chrome.retries=0;self.chrome.start()
                    elif action=='reconnect':self.chrome.reconnect()
                    elif action=='stop':self.chrome.stop()
                    elif action=='refresh':self.chrome.probe();self.chrome.snapshot()
                    elif action=='qn-open':
                        import qn_sync
                        self.chrome.start()
                        p=self.pages.get('qn') or self.chrome.adopt('qn','myseller.taobao.com')
                        if not p or p.is_closed():
                            p=self.context.new_page();self.pages['qn']=p;self.assigned.add(p);p.goto(qn_sync.URLS[0],wait_until='domcontentloaded')
                        p.bring_to_front()
                except Exception as e:
                    logging.exception('Chrome control failed');self.chrome.state='操作失败：'+str(e)[:180]
                finally:
                    with self.app.lock:self.todo.discard(k)
                continue
            if k=='qn':
                try:
                    import qn_sync
                    self.status[k]=qn_sync.collect(self,action[1])
                except Exception as e:self.status[k]='同步未完成：'+str(e)[:180]
                finally:
                    with self.app.lock:self.todo.discard(k)
                continue
            if isinstance(action,tuple):
                try:
                    if action[0]=='resume':self.perform_resume(*action[1:])
                    else:self.perform(*action[1:])
                except ValueError as e:self.note(str(e)[:200])
                except Exception as e:self.note('未完成，请核对窗口、登录和导出记录，勿重复提交（'+type(e).__name__+'）')
                finally:
                    with self.app.lock:
                        self.mj['busy']=False;self.todo.discard(k)
                continue
            try:self.execute(k,action,dict(url=maij.URL) if k=='mj' else self.app.settings()[k])
            except ValueError as e:self.status[k]=str(e)[:180]
            except Exception as e:self.status[k]='操作未完成，请核对 Chrome、登录状态及导出步骤（'+type(e).__name__+'）'
            finally:
                with self.app.lock:self.todo.discard(k)
    def check(self,k,p):
        if k=='qn':return '千牛采集窗口'
        if p.is_closed():return '窗口已关闭'
        if p.url=='about:blank':return '等待页面'
        if urlsplit(p.url).hostname!=urlsplit(BASE[k]).hostname:return '请在专用窗口完成登录或授权'
        for f in p.frames:
            if re.search(r'/(?:login|passport|captcha|verify)(?:[/?#.]|$)',f.url,re.I) or f.locator('input[type=password]:visible').count():return '等待手动登录或验证'
        return ''
    def execute(self,k,action,c):
        if action=='close':
            if k=='mj':self.watching=None
            p=self.pages.pop(k,None)
            if p and not p.is_closed() and not self.chrome.external:p.close()
            if p:self.assigned.discard(p)
            self.hint[k]=''
            self.status[k]='窗口已关闭'
            return
        self.chrome.start()
        page=self.pages.get(k) or self.chrome.adopt(k,urlsplit(BASE[k]).hostname)
        fresh=not page or page.is_closed()
        if fresh:
            page=self.context.new_page()
            self.pages[k]=page;self.assigned.add(page)
            page.on('download',lambda d:self.download(k,d) if self.pages.get(k) is page else None)

        if action=='capture':
            candidates=[p for p in self.context.pages if urlsplit(p.url).hostname==urlsplit(BASE[k]).hostname and not p.is_closed() and p not in self.assigned]
            if len(candidates)==1 and candidates[0].evaluate("document.visibilityState==='visible'"):
                page=candidates[0]
                self.pages[k]=page;self.assigned.add(page)
                page.on('download',lambda d:self.download(k,d) if self.pages.get(k) is page else None)
                fresh=False
        if action=='open' and not fresh:
            page.bring_to_front()
            self.status[k]='已切换到专用窗口'
            return
        if fresh or action=='run':
            dest=check_url(k,c['url'])
            page.goto(dest,wait_until='domcontentloaded',timeout=45000)
        page.bring_to_front()
        if action=='open':
            self.status[k]='请登录并核对店铺，可在此窗口手动下载'
            return
        error=self.check(k,page)
        if error:raise ValueError(error)
        if action=='capture':
            url=check_url(k,page.url)
            self.app.update_url(k,url)
            self.status[k]='已保存当前报表地址'
            return
        steps=c['steps'].splitlines()
        if not steps:raise ValueError('请先填写导出按钮的准确文字')
        self.status[k]='正在执行导出'
        for i,label in enumerate(steps):
            label=label.strip().replace('{昨天}',(now().date()-timedelta(days=1)).isoformat())
            end=time.monotonic()+35
            while True:
                error=self.check(k,page)
                if error:raise ValueError(error)
                hits=[]
                for frame in page.frames:
                    if urlsplit(frame.url).hostname!=urlsplit(BASE[k]).hostname:continue
                    found=frame.get_by_text(label,exact=True)
                    hits.extend(x for x in found.all() if x.is_visible())
                if len(hits)==1:break
                if len(hits)>1:raise ValueError('找到多个「'+label+'」，请改用手动导出')
                if time.monotonic()>end:raise ValueError('未找到「'+label+'」，请检查登录及操作步骤')
                page.wait_for_timeout(400)
            if i==len(steps)-1:
                with page.expect_download(timeout=90000):hits[0].click(timeout=8000)
            else:
                hits[0].click(timeout=8000)
                page.wait_for_timeout(700)
    def raw_dir(self):
        p=self.app.root/'chrome-downloads';p.mkdir(exist_ok=True);return p
    def watch_new_page(self,page):
        def capture(d):
            if page not in self.assigned and self.watching and not self.mj.get('downloaded'):
                self.download('mj',d)
        page.on('download',capture)
    def received(self):
        if self.mj.get('downloaded'):return True
        if not self.watching:return False
        # Chrome may save a GUID without a page download event. Only recover a
        # new, stable file from this dedicated profile, validated against the batch.
        for p in self.raw_dir().glob('*'):
            if p in self.raw_seen or not p.is_file() or p.suffix in ('.tmp','.crdownload'):continue
            try:
                st=p.stat();sig=(st.st_size,st.st_mtime_ns)
                if self.raw_stable.get(p)!=sig:self.raw_stable[p]=sig;continue
                with p.open('rb') as f:magic=f.read(8)
                ext='.xlsx' if magic.startswith(b'PK\x03\x04') else '.xls' if magic==bytes.fromhex('d0cf11e0a1b11ae1') else None
                if not ext:continue
                target=self.app.folder('material' if self.mj.get('kind')=='material' else 'middle')/(('掌柜透明素材链接_' if self.mj.get('kind')=='material' else '掌柜阶梯价中间表_')+now().strftime('%Y%m%d')+'_'+secrets.token_hex(3)+ext)
                shutil.copyfile(p,target)
                try:nr=maij.check_file(target,self.watching[1],self.mj.get("kind","sku"))
                except Exception as e:self.note('下载文件校验：'+str(e)[:140]);target.unlink(missing_ok=True);self.raw_seen.add(p);continue
                self.app.ingest('material' if self.mj.get('kind')=='material' else 'mj',target)
                with self.app.lock:
                    fid=self.app.db.execute('select id from files where name=?',(target.name,)).fetchone()[0]
                    self.mj.update(file=fid,rows=nr,downloaded=True);self.mark_resume_done()
                    self.note(f'已恢复下载文件 · {nr} 行数据');self.watching=None
                return True
            except OSError:continue
        return False
    def download(self,k,d):
        if k=='mj' and (self.mj.get('downloaded') or getattr(self,'saving_mj',False)):return
        if k=='mj':self.saving_mj=True

        ext=Path(d.suggested_filename).suffix.lower()
        if k!='mj' and ext not in ('.xlsx','.xls','.csv'):
            self.status[k]='请导出 XLSX、XLS 或 CSV'
            return
        if k=='mj':ext='.pending'
        p=self.app.folder(('material' if self.mj.get('kind')=='material' else 'middle') if k=='mj' else 'reports')/(k+'_'+now().strftime('%Y%m%d_%H%M%S')+'_'+secrets.token_hex(3)+ext)
        try:
            d.save_as(p)
            if k=='mj':
                with p.open('rb') as f:magic=f.read(8)
                if magic.startswith(b'PK\x03\x04'):ext='.xlsx'
                elif magic==bytes.fromhex('d0cf11e0a1b11ae1'):ext='.xls'
                elif Path(d.suggested_filename).suffix.lower()=='.csv':ext='.csv'
                else:raise ValueError('下载文件不是可识别的 Excel，原文件已保留')
                target=p.with_name(now().strftime('%Y%m%d')+('掌柜透明素材链接_' if self.mj.get('kind')=='material' else '掌柜阶梯价中间表_')+secrets.token_hex(3)+ext)
                p.rename(target);p=target
                verify_file(p)
                if self.watching:maij.check_file(p,self.watching[1],self.mj.get("kind","sku"))
            self.status[k]=self.app.ingest('material' if k=='mj' and self.mj.get('kind')=='material' else k,p)
            if k=='mj' and self.watching:
                token,ids=self.watching
                self.mj['downloaded']=True
                try:
                    nr=maij.check_file(p,ids,self.mj.get("kind","sku"))
                    with self.app.lock:
                        fid=self.app.db.execute('select id from files where name=?',(p.name,)).fetchone()[0]
                        self.mj.update(file=fid,rows=nr);self.mark_resume_done()
                        self.note(f'已核对 {len(ids)} 个商品、{nr} 行数据')
                        self.watching=None
                except ValueError as e:self.note('文件已保存。'+str(e)[:130]+'，请检查最近导出')
                except Exception:self.note('文件已保存，但无法核对本批 SKU。请检查最近导出')
        except ValueError as e:
            self.status[k]=str(e)[:180]
            if k=='mj' and self.watching:self.note(self.status[k])
        except Exception as e:
            self.status[k]='文件下载或解析失败：'+str(e)[:140]
            if k=='mj' and self.watching:self.note(self.status[k])

        finally:
            if k=='mj':self.saving_mj=False
