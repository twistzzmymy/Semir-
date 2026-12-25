import base64, json, re, os, sys, sqlite3, secrets, threading, time, logging, webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from datetime import timedelta
from reports import BASE, NAMES, parse, combine, verify_file, check_url
from bot import Bot, stamp, tag
import maij
from browser_tasks import Browser,today,now
DIR=Path(__file__).resolve().parent
HOST='127.0.0.1'
PORT=18763
ORIGIN='http://'+HOST+':'+str(PORT)
TOKEN=secrets.token_urlsafe(32)
def spawn(fn,*args):
    t=threading.Thread(target=fn,args=args,daemon=True)
    t.start()
def defaults(k):return dict(url=BASE[k],steps='',col='' if k=='mj' else NAMES[k],datecol='',sheet='',time='10:30',auto=False)
def validate(k,c):
    cfg={a:str(c.get(a,'')).strip() for a in defaults(k) if a!='auto'}
    check_url(k,cfg['url'])
    if any(len(v)>2048 for v in cfg.values()):raise ValueError('设置项过长')
    if not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',cfg['time']):raise ValueError('请使用 24 小时制时间')
    cfg['auto']=c.get('auto') is True
    steps=[x.strip() for x in cfg['steps'].splitlines() if x.strip()]
    if len(steps)>15 or any(len(x)>80 or re.search(r'删除|支付订单|下单|付款|确认报名|提交报名|发货|退款|注销|转账|提现|授权|登录|绑定|修改密码',x) for x in steps):raise ValueError('仅填写筛选和导出步骤，不得包含交易或授权')
    if steps and not re.search('下载|导出|[Ee]xport|[Dd]ownload',steps[-1]):raise ValueError('最后一步须为导出或下载按钮')
    if cfg['auto'] and not steps:raise ValueError('启用定时导出前，请先配置导出步骤')
    cfg['steps']='\n'.join(steps)
    return cfg

class Workbench:
    def __init__(self,root,keys):
        self.root=root
        for sub in ('exports','review'): (root/sub).mkdir(parents=True,exist_ok=True)
        self.lock=threading.RLock()
        db=self.db=sqlite3.connect(root/'local.db',isolation_level=None,check_same_thread=False)
        db.row_factory=sqlite3.Row
        db.executescript('''
        CREATE TABLE IF NOT EXISTS config(k TEXT PRIMARY KEY,val TEXT);
        CREATE TABLE IF NOT EXISTS schedule(k TEXT,d TEXT,PRIMARY KEY(k,d));
        CREATE TABLE IF NOT EXISTS files(id TEXT PRIMARY KEY,k TEXT,name TEXT,at TEXT);
        CREATE TABLE IF NOT EXISTS file_paths(id TEXT PRIMARY KEY,path TEXT);
        CREATE TABLE IF NOT EXISTS amounts(k TEXT,d TEXT,cents INTEGER,PRIMARY KEY(k,d));
        ''')
        self.bot=Bot(db,self.lock,keys)
        self.browser=Browser(self)
        self.awake=False
        with self.lock:
            if keys and self.get('robot')!=keys['robot']:
                db.execute('delete from binding')
                self.put('robot',keys['robot'])
    def get(self,k):
        row=self.db.execute('select val from config where k=?',(k,)).fetchone()
        return json.loads(row[0]) if row else None
    def put(self,k,v):self.db.execute('replace into config values(?,?)',(k,json.dumps(v,ensure_ascii=False)))
    def paths(self):
        defaults={k:str(self.root/v) for k,v in dict(middle='exports',reports='exports',output='报名文件',data='业务文件',review='review',material='素材数据').items()}
        with self.lock:defaults.update(self.get('save_paths') or {})
        return defaults
    def folder(self,k):
        p=Path(self.paths()[k]);p.mkdir(parents=True,exist_ok=True);return p
    def archive(self,k,name,data):
        if k not in ('output','data','middle','material'):raise ValueError('无效文件类别')
        if not re.fullmatch(r'[^<>:"/\\|?*\x00-\x1f]{1,180}',name) or name in ('.','..') or name.endswith(('.', ' ')):raise ValueError('无效文件名')
        if Path(name).suffix.lower() not in ('.xlsx','.xls','.csv','.txt','.json','.zip'):raise ValueError('不支持的文件类型')
        folder=self.folder(k);p=folder/name
        for i in range(10000):
            try:
                with p.open('xb') as f:f.write(data)
                return str(p)
            except FileExistsError:p=folder/(Path(name).stem+'_'+str(i+1)+Path(name).suffix)
        raise ValueError('同名文件过多')
    def settings(self):
        with self.lock:return {k:self.get(k) or defaults(k) for k in BASE}
    def update_url(self,k,url):
        with self.lock:
            c=self.settings()[k];c.update(url=url,auto=False)
            self.put(k,c)
    def metrics(self):
        bins={'shop':{},'jhs':{}}
        for k,d,v in self.db.execute('select * from amounts'):bins[k][d]=v
        return combine(bins['shop'],bins['jhs'],today())
    def ingest(self,k,path):
        verify_file(path)
        data=None if k in ('mj','material') else parse(path,k,self.settings()[k])
        with self.lock:
            db=self.db
            db.execute('begin')
            try:
                if data:
                    db.executemany('replace into amounts values(?,?,?)',[(k,d,v) for d,v in data.items() if d<today()])
                fid=tag();db.execute('insert into files values(?,?,?,?)',(fid,k,path.name,stamp()));db.execute('insert into file_paths values(?,?)',(fid,str(path.resolve())))
                db.execute('commit')
            except Exception:
                db.execute('rollback');raise
            if not data:return '已下载，可在文件管理中导入'
            hist={x['date']:x for x in self.metrics()}
            yesterday=(now().date()-timedelta(days=1)).isoformat()
            return f'已读取 {len(data)} 天。'+('缺少昨日数据，请核对报表时间' if yesterday not in data else ('昨日数据已配齐' if yesterday in hist else '等待另一项金额或核对异常值'))
    def state(self):
        with self.lock:
            db=self.db
            b=self.bot
            return dict(awake=self.awake,mj=dict(self.browser.mj),config={**self.settings(),'mj':dict(defaults('mj'),url=maij.URL)},pin=b.pin if b.keys else '',candidate=b.candidate,binding=b.binding(),bot=b.note,
                status=dict(self.browser.status),hint=dict(self.browser.hint),metrics=self.metrics(),
                jobs=[dict(r) for r in db.execute('select id,batch,name,n,stage,updated,reason,notice,staff from jobs order by rowid desc')],
                files=[dict(r) for r in db.execute('select * from files order by rowid desc limit 40')])
    def action(self,p):
        a=p.get('action');k=p.get('k')
        if a=='pick-folder':
            if os.name!='nt':raise ValueError('原生目录选择仅支持 Windows')
            import subprocess
            code="import tkinter as t;from tkinter import filedialog;r=t.Tk();r.withdraw();r.attributes('-topmost',True);p=filedialog.askdirectory(parent=r,initialdir=sys.argv[1] if len(sys.argv)>1 else None);print(p);r.destroy()"
            env=dict(os.environ,PYTHONIOENCODING='utf-8')
            result=subprocess.run([sys.executable,'-c','import sys;'+code,str(p.get('initial',''))],capture_output=True,encoding='utf-8',env=env,timeout=300)
            if result.returncode:raise ValueError('无法打开系统目录选择器')
            return dict(path=result.stdout.strip())
        if a=='open-folder':
            if os.name!='nt':raise ValueError('仅支持 Windows')
            os.startfile(str(self.folder(p['kind'])))
            return {}
        if a=='diag-state':
            d=self.browser.diag;return dict(active=d.active,status=d.status,path=d.path,count=len(d.events),busy='diag' in self.browser.todo,exists=bool(d.path and Path(d.path).is_file()),history=sorted([x.stem for x in d.backup.glob('*.jsonl')],reverse=True))
        if a=='diag-open':
            d=self.browser.diag
            if not d.path or not Path(d.path).is_file():raise ValueError('文件不存在，请重新导出或浏览器下载')
            os.startfile(str(Path(d.path).parent));return {}
        if a=='diag-restore':
            with self.lock:
                if self.browser.todo:raise ValueError('请等待任务完成')
                self.browser.diag.load(p['session'])
            return {}
        if a=='diag-control':
            op=p.get('op')
            if op not in ('start','capture','stop','export'):raise ValueError('未知诊断操作')
            with self.lock:
                if self.browser.todo:raise ValueError('请等待当前任务完成')
                self.browser.todo.add('diag');self.browser.q.put(('diag',op))
            return {}
        if a=='chrome-state':
            with self.lock:return dict(state=self.browser.chrome.state,port_state=self.browser.chrome.port_state,cdp=self.browser.chrome.config(),tabs=self.browser.chrome.tabs,profile=str(self.browser.chrome.profile()),busy=list(self.browser.todo),hint=dict(self.browser.hint),status=dict(self.browser.status))
        if a=='chrome-cdp':
            with self.lock:
                if self.browser.todo or self.browser.context is not None:raise ValueError('请先断开浏览器并等待任务结束')
                mode=p.get('mode');port=int(p.get('port',9222))
                if mode != 'external' or not 1024<=port<=65535:raise ValueError('连接模式或端口无效')
                self.put('chrome_cdp',dict(mode=mode,port=port))
            return {}
        if a=='chrome-control':
            op=p.get('op')
            if op not in ('start','stop','qn-open','refresh','reconnect'):raise ValueError('未知浏览器操作')
            with self.lock:
                if self.browser.todo:raise ValueError('有任务正在执行，请等待完成')
                if op in ('stop','reconnect') and self.browser.diag.active:raise ValueError('请先结束并保存网页诊断')
                self.browser.todo.add('chrome');self.browser.q.put(('chrome',op))
            return {}
        if a=='chrome-profile':
            with self.lock:
                if self.browser.todo or self.browser.context is not None:raise ValueError('请先关闭专用 Chrome 并等待任务结束')
                q=Path(str(p.get('path','')).strip()).expanduser()
                if not q.is_absolute():raise ValueError('请选择绝对目录')
                q.mkdir(parents=True,exist_ok=True)
                if (q/'Local State').exists() and q.resolve()!=self.browser.chrome.profile().resolve():raise ValueError('请选择新的专用目录，不使用日常 Chrome 数据目录')
                self.put('chrome_profile',str(q.resolve()))
            return {}
        if a=='save-paths':
            paths=p.get('paths',{});clean={};errors={}
            labels=dict(middle='中间表',material='透明素材',data='业务资料',reports='平台报表',review='复核附件')
            for k,v in paths.items():
                if k not in labels:continue
                try:
                    q=Path(str(v).strip()).expanduser()
                    if not q.is_absolute():raise ValueError('请选择完整绝对目录')
                    q.mkdir(parents=True,exist_ok=True)
                    probe=q/('.write-test-'+tag())
                    with probe.open('xb') as f:f.write(b'test')
                    probe.unlink();clean[k]=str(q.resolve())
                except (OSError,ValueError) as e:errors[k]=labels[k]+'：'+str(e)
            with self.lock:
                old=self.get('save_paths') or {};old.update(clean);self.put('save_paths',old)
            return dict(paths=self.paths(),errors=errors)
        if a=='get-paths':return dict(paths=self.paths(),database=str(self.root/'local.db'))
        if a=='archive':return dict(path=self.archive(p['kind'],p['name'],base64.b64decode(p['data'],validate=True)))
        if a=='qn-state':
            with self.lock:
                cfg=self.get('qn_config') or {};return dict(config=cfg,records=(self.get('qn_records') or {}).get(cfg.get('store',''),{}),status=self.browser.status.get('qn','尚未同步'),busy='qn' in self.browser.todo)
        if a=='qn-config':
            store=str(p.get('store','')).strip();tm=str(p.get('time','10:30'))
            if not store or len(store)>100 or not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d',tm):raise ValueError('请填写准确店铺名和北京时间')
            with self.lock:self.put('qn_config',dict(store=store,time=tm,auto=p.get('auto') is True))
            return dict(message='已保存')
        if a=='qn-sync':
            cfg=self.get('qn_config') or {}
            if not cfg.get('store'):raise ValueError('请先保存店铺名称')
            self.browser.qn_submit(cfg['store']);return dict(message='已加入同步队列')
        if a=='state':return self.state()
        if a=='check':
            if not self.bot.keys:raise ValueError('请先设置机器人凭据并重启')
            try:self.bot.access()
            except Exception:raise ValueError('应用认证失败，请检查凭据及网络')
            return dict(message='应用认证成功。群内发送绑定码可验证 Stream 收消息。')
        if a=='maij-resume':return self.browser.resume(p.get('kind'))
        if a=='maij':
            return self.browser.batch(p.get('ids'),p.get('submit') is True,p.get('operator',''),p.get('kind','sku'))
        if a=='configure' and k in BASE:
            c=validate(k,p['config'])
            with self.lock:self.put(k,c)
            return {}
        if a=='browser':
            if k=='mj' and p.get('op') not in ('open','close'):raise ValueError('请通过指定商品功能导出')
            self.browser.submit(k,p['op']);return {}
        if a=='bind':self.bot.bind(p['token']);return {}
        if a=='enable':
            with self.lock:
                b=self.bot.binding()
                if not b or not self.bot.keys or b['grp']!=p.get('grp') or b['staff']!=p.get('staff'):raise ValueError('请核对绑定群和复核人')
                self.db.execute('update binding set enabled=?',(int(p.get('enabled') is True),))
            return {}
        if a=='import' and k in BASE:
            ext=p['ext'].lower()
            if ext not in ('.csv','.xls','.xlsx'):raise ValueError('不支持的格式')
            path=self.folder('middle' if k=='mj' else 'reports')/(k+'_'+tag()+ext)
            path.write_bytes(base64.b64decode(p['data'],validate=True))
            return dict(message=self.ingest(k,path))
        if a=='review':
            jid=p['id']
            if not re.fullmatch('r[a-f0-9]{32}',jid) or not re.fullmatch(r'[^<>:"/\\|?*\x00-\x1f]{1,140}\.xlsx',p['name']):raise ValueError('文件名或批次无效')
            with self.lock:
                b=self.bot.binding()
                if not b.get('enabled') or b['grp']!=p.get('grp') or b['staff']!=p.get('staff'):raise ValueError('群或人员已变化，请核对后重试')
                if self.db.execute('select 1 from jobs where id=?',(jid,)).fetchone():return {}
                path=self.folder('review')/(jid+'.xlsx')
                path.write_bytes(base64.b64decode(p['data'],validate=True));verify_file(path)
                self.db.execute("insert into jobs(id,batch,filepath,name,n,grp,staff,stage,updated) values(?,?,?,?,?,?,?,'已排队',?)",(jid,tag(),str(path),p['name'],int(p['n']),b['grp'],b['staff'],stamp()))
            spawn(self.bot.deliver,jid);return {}
        if a in ('retry','remind'):
            with self.lock:
                j=self.db.execute('select * from jobs where id=?',(p['id'],)).fetchone()
                b=self.bot.binding()
                if not j or b.get('grp')!=j['grp'] or b.get('staff')!=j['staff']:raise ValueError('复核对象已变更')
                if a=='retry' and j['stage'] in ('发送待核查','认证或上传失败，可重试','已排队'):
                    self.db.execute("update jobs set stage='已排队' where id=?",(j['id'],));spawn(self.bot.deliver,j['id'])
                elif a=='remind' and j['stage']=='待复核':spawn(self.bot.notify,j)
                else:raise ValueError('状态已改变，请刷新')
            return {}
        raise ValueError('不支持的操作')

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def sendbytes(self,data,mime,code=200):
        self.send_response(code)
        for k,v in [('Content-Type',mime),('Cache-Control','no-store'),('X-Frame-Options','DENY'),('Referrer-Policy','no-referrer'),('X-Content-Type-Options','nosniff'),('Content-Length',str(len(data)))]:
            self.send_header(k,v)
        self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.headers.get('Host')!=ORIGIN[7:]:return self.send_error(403)
        if self.path=='/':
            body=(DIR/'index.html').read_text('utf-8').replace('__LOCAL_TOKEN__',TOKEN)
            return self.sendbytes(body.encode(),'text/html; charset=utf-8')
        if self.path in ('/xlsx.full.min.js','/jszip.min.js','/echarts.min.js'):
            path=DIR/self.path[1:]
            if path.exists():return self.sendbytes(path.read_bytes(),'application/javascript')
        self.send_error(404)
    def generate(self):
        import excel_export
        def frame(**d):
            self.wfile.write(json.dumps(d,ensure_ascii=False).encode()+b'\n')
            self.wfile.flush()
        self.send_response(200)
        self.send_header('Content-Type','application/octet-stream')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Connection','close')
        self.end_headers();self.close_connection=True
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<=100*1024*1024:raise ValueError('请求过大，请分批导出')
            meta,raw=self.rfile.read(n).split(b'\n',1)
            result=excel_export.render(json.loads(meta),raw,lambda pct,msg:frame(percent=pct,message=msg))
            frame(size=len(result))
            self.wfile.write(result)
        except (BrokenPipeError,ConnectionResetError):return
        except ValueError as e:frame(error=str(e)[:160])
        except Exception as e:frame(error='生成失败，请核对空白模板和列设置（'+type(e).__name__+'）')
    def do_POST(self):
        if self.path not in ('/api','/make') or self.headers.get('Host')!=ORIGIN[7:] or self.headers.get('Origin')!=ORIGIN or self.headers.get('X-Workbench')!=TOKEN:return self.send_error(403)
        if self.path=='/make':return self.generate()
        try:
            n=int(self.headers.get('Content-Length',0))
            if n<=0 or n>72*1024**2:raise ValueError('请求大小异常，请使用 50 MB 以内的文件')
            p=json.loads(self.rfile.read(n))
            if p['action']=='diag-download':
                with app.lock:
                    if app.browser.todo or app.browser.diag.active:raise ValueError('请先结束记录并等待任务完成')
                    data=app.browser.diag.package()
                return self.sendbytes(data,'application/zip')
            if p['action']=='file':
                with app.lock:r=app.db.execute('select name from files where id=?',(p['id'],)).fetchone()
                if not r:raise ValueError('没有找到文件')
                with app.lock:loc=app.db.execute('select path from file_paths where id=?',(p['id'],)).fetchone()
                return self.sendbytes((Path(loc[0]) if loc else app.root/'exports'/r['name']).read_bytes(),'application/octet-stream')
            result=app.action(p)
        except (json.JSONDecodeError,UnicodeError):result={'error':'无法识别文件编码或请求格式'}
        except ValueError as e:result={'error':str(e)[:160]}
        except Exception as e:result={'error':'请求失败，请检查文件和配置（'+type(e).__name__+'）'}
        self.sendbytes(json.dumps(result,ensure_ascii=False).encode(),'application/json')
if __name__=='__main__':
    from configure import read
    
    root=Path(os.environ['LOCALAPPDATA'])/'ActivityWorkbench'
    root.mkdir(parents=True,exist_ok=True)
    logging.basicConfig(filename=str(root/'browser-service.log'),level=logging.WARNING,format='%(asctime)s %(levelname)s %(message)s',encoding='utf-8')
    try:server=ThreadingHTTPServer((HOST,PORT),Handler)
    except OSError:raise SystemExit('18763 端口被占用，请先关闭旧版服务窗口，再启动 V6.6。')
    app=Workbench(root,read())
    spawn(app.bot.listen);spawn(app.browser.loop)
    print('活动报名工作台 V6.6    '+ORIGIN+'    请保持本窗口运行。Ctrl+C 停止。')
    print('本机数据目录',root)
    webbrowser.open(ORIGIN+'/#automation')
    if sys.platform=='win32':
        import ctypes
        app.awake=bool(ctypes.windll.kernel32.SetThreadExecutionState(0x80000001))
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:
        if app.awake:ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
        server.server_close()
