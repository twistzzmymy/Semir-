"""Read local report exports. One unambiguous value per business date."""
import csv, io, re, zipfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from urllib.parse import urlsplit, parse_qsl

BASE={'shop':'https://sycm.taobao.com/','jhs':'https://sycm.taobao.com/','mj':'https://tb.maijsoft.cn/'}
NAMES={'shop':'全店支付金额','jhs':'聚划算支付金额','mj':'掌柜软件'}
def check_url(k,url):
    p=urlsplit(url)
    if (p.scheme!='https' or p.hostname!=urlsplit(BASE[k]).hostname or p.username or p.password
        or p.port not in (443,None) or re.search(r'[\\\s]',url)):
        raise ValueError('请填写对应平台的 HTTPS 报表地址')
    if re.search(r'(?i)(?:^|[?#&/])(code|state|access_token|token|session|ticket|authcode|auth_code|sign|password)=',url) or any(x.lower() in ('code','state','token','access_token','sign') for x,y in parse_qsl(p.query,keep_blank_values=True)):
        raise ValueError('请登录后复制稳定的报表地址，去掉授权码、令牌或签名')
    return url

def verify_file(path):
    if not 0<path.stat().st_size<=50*1024*1024: raise ValueError('空文件或文件超过 50 MB')
    ext=path.suffix.lower()
    if ext=='.xlsx':
        try:
            with zipfile.ZipFile(path) as z:
                if 'xl/workbook.xml' not in z.namelist() or sum(x.file_size for x in z.infolist())>300*1024*1024: raise ValueError('工作簿格式或大小异常')
        except zipfile.BadZipFile: raise ValueError('无效的 XLSX 文件')
    elif ext=='.xls':
        with path.open('rb') as f:
            if f.read(4)!=bytes.fromhex('d0cf11e0'): raise ValueError('文件并非标准 XLS，请另存为 XLSX')
    elif ext=='.csv':
        with path.open('rb') as f:
            if b'<' in f.read(80).lower().lstrip()[:1]: raise ValueError('收到网页，可能需要重新登录')
    else: raise ValueError('请导出 XLSX、XLS 或 CSV')

def sheets(path):
    verify_file(path)
    if path.suffix.lower()=='.csv':
        raw=path.read_bytes()
        try: txt=raw.decode('utf-8-sig')
        except UnicodeDecodeError: txt=raw.decode('gb18030')
        yield 'CSV',csv.reader(io.StringIO(txt),delimiter='\t' if '\t' in txt[:200] else ',')
    elif path.suffix.lower()=='.xls':
        import xlrd
        wb=xlrd.open_workbook(str(path),on_demand=True)
        for sh in wb.sheets():
            yield sh.name,([xlrd.xldate_as_datetime(c.value,wb.datemode) if c.ctype==xlrd.XL_CELL_DATE else c.value for c in sh.row(i)] for i in range(sh.nrows))
        wb.release_resources()
    else:
        import openpyxl
        wb=openpyxl.load_workbook(path,read_only=True,data_only=True,keep_links=False)
        try:
            for sh in wb:
                if sh.sheet_state=='visible': yield sh.title,sh.values
        finally: wb.close()

def day(v):
    if isinstance(v,datetime):return v.date().isoformat()
    if isinstance(v,date):return v.isoformat()
    s=str(v).strip().removesuffix('.0').replace('年','-').replace('月','-').replace('日','').replace('/','-').replace('.','-')
    for fmt in ('%Y-%m-%d','%Y%m%d','%Y-%m-%d %H:%M:%S'):
        try:return datetime.strptime(s,fmt).date().isoformat()
        except ValueError:pass
    return None

def amount(v):
    s=re.sub(r'[¥￥,，\s元]','',str(v))
    try:
        a=Decimal(s)
        if not a.is_finite() or a<0 or a>Decimal('1e16') or a!=a.quantize(Decimal('.01')):raise ValueError()
        return int(a*100)
    except (InvalidOperation, ValueError):raise ValueError('金额异常，请使用以元为单位的原始数值，最多两位小数')

def parse(path,k,cfg):
    def norm(v):return re.sub(r'\s|[（(]元[）)]','',str(v or ''))
    target=norm(cfg['col'] or NAMES[k])
    dates={norm(cfg['datecol'])} if cfg['datecol'] else {'日期','时间','统计日期','数据日期','交易日期','自然日','日期时间'}
    out={}
    for sn,rows in sheets(path):
        if cfg['sheet'] and cfg['sheet']!=sn:continue
        ix=None
        for i,row in enumerate(rows):
            if ix is None:
                if i>=35:break
                head=list(map(norm,row))
                ds=[j for j,x in enumerate(head) if x in dates]
                if target not in head or not ds:continue
                if head.count(target)!=1 or len(ds)!=1:raise ValueError('表头不唯一，请指定日期列和金额列')
                ix=(ds[0],head.index(target))
                continue
            if len(row)<=max(ix):continue
            d=day(row[ix[0]])
            if not d:continue
            if d in out:raise ValueError(d+' 有多条记录，请先筛选到每天一条或指定工作表')
            out[d]=amount(row[ix[1]])
    if not out:raise ValueError('未找到日期及「'+target+'」，请核对工作表和表头')
    return out

def combine(shop,jhs,today):
    result=[]
    for d in sorted(set(shop)&set(jhs)):
        if d>=today:continue
        a,b=shop[d],jhs[d]
        if a<=0 or b>a:continue
        r=(Decimal(b)*100/a).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
        result.append(dict(date=d,all_pay=a/100,jhs_pay=b/100,penetration_rate=float(r)))
    return result
