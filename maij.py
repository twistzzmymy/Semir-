"""Targeted SKU export. No credentials, fixed business page, fail closed."""
import re,unicodedata
from dataclasses import dataclass
from urllib.parse import urlsplit
from reports import sheets
URL='https://tb.maijsoft.cn/item/export'
LIMIT=10000
def ids_of(values):
    if not isinstance(values,list):raise ValueError('缺少商品清单')
    ids=[]
    for v in values:
        if not isinstance(v,str):raise ValueError('请使用文本商品 ID')
        v=unicodedata.normalize('NFKC',v).strip()
        if not re.fullmatch('[0-9]{1,32}',v):raise ValueError('商品 ID 含空值或非数字，请检查原始货表')
        ids.append(v)
    ids=list(dict.fromkeys(ids))
    if not 0<len(ids)<=LIMIT:raise ValueError('每批须包含 1 至 10,000 个不同商品 ID')
    return ids

def trusted(url):
    p=urlsplit(url)
    return p.scheme=='https' and p.hostname=='tb.maijsoft.cn' and p.port in (443,None) and not p.username and p.path.rstrip('/')=='/item/export'
def check_material(path,ids):
    expected=set(ids);got=set();n=0
    for _,rows in sheets(path):
        for i,row in enumerate(rows):
            if i==0:
                h=[compact(str(x or '')) for x in row]
                if set(x for x in h if x)!=set(('商品ID','透明素材图链接')):raise ValueError('素材表字段不符')
                a,b=h.index('商品ID'),h.index('透明素材图链接');continue
            if not any(str(x or '').strip() for x in row):continue
            row=list(row)+[None]*max(0,max(a,b)+1-len(row))
            pid=str(row[a] or '').strip().removesuffix('.0');url=str(row[b] or '').strip()
            if (not isinstance(row[a],str) and len(pid)>15) or pid not in expected or pid in got:raise ValueError('素材商品ID超范围或重复')
            if url and (urlsplit(url).scheme not in ('http','https') or not urlsplit(url).hostname):raise ValueError('素材链接格式异常')
            got.add(pid);n+=1
        break
    if got!=expected:raise ValueError('素材表缺少指定商品')
    return n

def check_file(path,ids,kind='sku'):
    if kind=='material':return check_material(path,ids)
    expected=set(ids);got=set();n=0
    def norm(x):return re.sub(r'\s+','',str(x or '')).upper()
    def as_id(x):
        s=unicodedata.normalize('NFKC',str(x or '')).strip().lstrip("'")
        s=re.sub(r'^([0-9]+)\.0+$',r'\1',s)
        if not re.fullmatch('[0-9]+',s) or (not isinstance(x,str) and len(s)>15):raise ValueError('商品或 SKU 编号为空、非数字或有精度风险')
        return s
    found=False
    for sn,rows in sheets(path):
        for i,row in enumerate(rows):
            if not found:
                if i>=35:break
                h=[norm(x) for x in row]
                if not all(h.count(x)==1 for x in ('商品ID','SKUID','商家编码')):continue
                pid,sku,code=[h.index(x) for x in ('商品ID','SKUID','商家编码')]
                found=True
                continue
            if not any(str(x or '').strip() for x in row):continue
            row=list(row)+[None]*max(0,max(pid,sku,code)+1-len(row))
            product=as_id(row[pid])
            if not str(row[sku] or '').strip():
                if product not in expected:raise ValueError('文件包含本批之外的商品')
                got.add(product);continue
            as_id(row[sku])
            if product not in expected:raise ValueError('文件包含本批之外的商品，未自动匹配')
            got.add(product);n+=1
        break
    if not found:raise ValueError('首个工作表缺少商品 ID、SKU ID 或商家编码')
    if expected-got:raise ValueError(f'缺少 {len(expected-got)} 个商品，未自动匹配')
    return n

# Mark only unambiguous native checkbox controls adjacent to the required labels.
MARK=r"""() => {
 const norm=s=>(s||'').replace(/\s/g,'').toUpperCase();
 const visible=e=>!!e&&e.getClientRects().length>0&&getComputedStyle(e).visibility!=='hidden';
 const keys=['出售中的商品','仓库中的商品','商品ID','SKUID','商家编码'];
 const picked={};
 for (const box of document.querySelectorAll('input[type=checkbox]')){
  box.removeAttribute('data-wb-field');
  let cand=[...(box.labels||[])],p=box.parentElement;
  if (box.nextElementSibling) cand.push(box.nextElementSibling);
  for(let i=0;p&&i<4;i++,p=p.parentElement){
   if(p.querySelectorAll('input[type=checkbox]').length!==1)break;
   cand.push(p);
  }
  let matches=cand.filter(visible).map(el=>norm(el.innerText)).filter(t=>keys.includes(t));
  let names=[...new Set(matches)];
  if(names.length===1){let name=names[0];(picked[name]??=[]).push(box);}
 }
 for(const key of keys){
   if((picked[key]||[]).length!==1)return '无法唯一定位「'+key+'」';
   picked[key][0].setAttribute('data-wb-field',key);
 }
 return '';
}"""
def unique(loc,desc):
    opts=[x for x in loc.all() if x.is_visible()]
    if len(opts)!=1:raise ValueError('无法唯一识别「'+desc+'」，请在掌柜窗口核对')
    return opts[0]
def txt(page,s):return unique(page.get_by_text(s,exact=True),s)
def fields(page,change,kind="sku"):
    keys=["商品ID","透明素材图链接"] if kind=="material" else ["商品ID","SKUID","商家编码"]
    mark=MARK.replace("'商品ID','SKUID','商家编码'", ",".join(repr(k) for k in keys))
    error=page.evaluate(mark)
    if error:raise ValueError(error)
    for key,needed in [('出售中的商品',True),('仓库中的商品',False)]+[(k,True) for k in keys]:
        box=page.locator('input[data-wb-field="'+key+'"]')
        if change and box.is_checked()!=needed:
            if not box.is_enabled():raise ValueError('不可调整「'+key+'」')
            if box.is_visible() and box.evaluate('e=>getComputedStyle(e).opacity!=="0"'):
                try:box.set_checked(needed,timeout=1700)
                except Exception:
                    if box.is_checked()!=needed:unique(page.get_by_text(re.compile('^'+r'\s*'.join(key)+'$',re.I)),key).click(timeout=2200)
            else:
                label=box.locator('xpath=ancestor::label[1]')
                if label.count() and label.is_visible():label.click(timeout=2500)
                else:unique(page.get_by_text(re.compile('^'+r'\s*'.join(key)+'$',re.I)),key).click(timeout=2500)
            page.wait_for_timeout(140)
        if box.is_checked()!=needed:raise ValueError('勾选状态不符，请核对「'+key+'」')
    # Re-scan after each click: reactive UI can replace checkbox nodes.
    for _ in range(150):
        extra=page.evaluate(r"""() => {
          const required=[...document.querySelectorAll('input[data-wb-field]')].filter(e=>['商品ID','SKUID','商家编码'].includes(e.dataset.wbField));
          if(required.length!==KEYCOUNT)return -1;
          let p=required[0].parentElement;
          while(p&&!required.every(e=>p.contains(e)))p=p.parentElement;
          if(!p||p===document.body||p.querySelector('input[data-wb-field="出售中的商品"]'))return -1;
          for(const e of document.querySelectorAll('[data-wb-extra]'))e.removeAttribute('data-wb-extra');
          const extras=[...p.querySelectorAll('input[type=checkbox]')].filter(e=>!required.includes(e)&&e.checked&&!e.indeterminate);
          if(extras.length)extras[0].setAttribute('data-wb-extra','1');
          return extras.length;
        }""".replace("'商品ID','SKUID','商家编码'", ",".join(repr(k) for k in keys)).replace("KEYCOUNT",str(len(keys))))
        if extra<0:raise ValueError('无法定位导出字段区域')
        if not extra:break
        if not change:raise ValueError('存在额外导出字段，请取消后重试')
        e=page.locator('input[data-wb-extra="1"]')
        try:e.uncheck(timeout=1500)
        except Exception:
            label=e.locator('xpath=ancestor::label[1]')
            if label.count() and label.is_visible():label.click(timeout=2000)
            else:e.evaluate('e=>e.click()')
        page.wait_for_timeout(180)
        error=page.evaluate(mark)
        if error:raise ValueError(error)
    else:raise ValueError('额外字段未能清除')
    if change:fields(page,False,kind)
    if not trusted(page.url):raise ValueError('已离开批量导出商品页')

def visible_ids(page):
    return [x for x in page.locator('textarea:visible').all() if re.search('每行|最多.*20000|商品ID',x.get_attribute('placeholder') or '',re.I)]
def fill(page,ids,kind="sku"):
    if not trusted(page.url):raise ValueError('请先进入掌柜批量导出商品页')
    page.get_by_text('开始导出',exact=True).first.wait_for(state='visible',timeout=15000)
    fields(page,True,kind)
    if not visible_ids(page):
        entry=page.get_by_placeholder(re.compile(r'选择或输入商品\s*ID',re.I))
        if entry.count()==1 and entry.is_visible():
            entry.evaluate("e=>e.setAttribute('data-wb-entry','1')")
            entry.click(timeout=2500)
            page.wait_for_timeout(400)
    if not visible_ids(page):
        # Some versions show a compact ID entry box before the popover.
        compact=page.get_by_text('指定商品',exact=True)
        if compact.count()==1:
            compact.evaluate("""e=>{for(let p=e.parentElement,i=0;p&&i<4;i++,p=p.parentElement){
            if((p.innerText||'').length>160)break;
            const a=[...p.querySelectorAll('input[type=text],input:not([type]),textarea')].filter(n=>n.getClientRects().length);
            if(a.length===1){a[0].setAttribute('data-wb-entry','1');break;}}}""")
            entry=page.locator('[data-wb-entry="1"]')
            if entry.count()==1:
                entry.click(timeout=2500);page.wait_for_timeout(400)
    if not visible_ids(page):
        txt(page,'选择商品').click(timeout=3500);page.wait_for_timeout(600)
    inputs=visible_ids(page)
    if len(inputs)!=1:raise ValueError('未识别指定商品多行输入框，请在掌柜窗口手动选择商品')
    area=inputs[0];area.fill('\n'.join(ids),timeout=5000)
    if area.input_value().splitlines()!=ids:raise ValueError('商品 ID 回读不一致')
    area.evaluate("""e=>{let p=e.parentElement;
        for(let i=0;p&&i<6;i++,p=p.parentElement){
          if(p.querySelectorAll('textarea').length>1 || (p.innerText||'').length>300)break;
          if(/已输入/.test(p.innerText)&&/确定/.test(p.innerText)){p.setAttribute('data-wb-picker','1');break;}
        }}""")
    panel=page.locator('[data-wb-picker="1"]:visible')
    if panel.count()!=1:raise ValueError('未识别已输入数量，已保留填写结果')
    for _ in range(16):
        match=re.search(r'已输入\s*([\d,]+)\s*个',panel.inner_text())
        if match and int(match[1].replace(',',''))==len(ids):break
        page.wait_for_timeout(160)
    else:raise ValueError('输入数量与本批不同，已暂停')
    unique(panel.get_by_text('确定',exact=True),'指定商品的确定').click(timeout=3000)
    panel.wait_for(state='hidden',timeout=4500)
    page.wait_for_timeout(350)
    fields(page,True,kind)
    # Re-check persisted selection outside the dismissed dialog.
    entry=page.locator('input[data-wb-entry="1"]:visible')
    if entry.count()==1:
        value=entry.input_value().strip()
        if value and re.fullmatch(r'[0-9\s,，;；]+',value):
            return re.split(r'[\s,，;；]+',value)==ids
        if selected([value],ids):return True
    evidence=page.evaluate("""()=>{let a=[...document.querySelectorAll('body *')].filter(e=>e.getClientRects().length&&e.innerText?.trim()==='指定商品');
        if(!a.length)return [];
        for(let p=a.at(-1).parentElement,i=0;p&&i<6;i++,p=p.parentElement){
          let t=p.innerText||'';
          if(t.length>300000||t.includes('导出内容'))break;
          if(!t.includes('选择商品') && !p.querySelector('[data-wb-entry]'))continue;
          return [t,...[...p.querySelectorAll('input,textarea')].filter(e=>e.getClientRects().length).map(e=>e.value)];
        }return []}""")
    return selected(evidence,ids)
def selected(evidence,ids):
    for s in evidence:
        if re.split(r'[\s,，;；]+',s.strip())==ids:return True
        if re.fullmatch(r'(?:指定商品\s*)?'+str(len(ids))+r'\s*个(?:商品)?',s.strip().replace(',','')):return True
        for m in re.finditer(r'(?:已选(?:择)?|已输入|已指定)\s*(?:商品)?\s*([0-9,]+)\s*个',s):
            if int(m[1].replace(',',''))==len(ids):return True
    return False

@dataclass(frozen=True)
class Record:
    rid: str
    owner: str
    scope: str
    columns: frozenset
    status: str
    count: str
    failed: str
    action: str

def compact(s):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC',s)).upper()

HEAD=('记录ID','导出时间','操作人','导出范围','导出内容','状态','商品数量','失败','操作')
REQUIRED=frozenset(('商品ID','SKUID','商家编码'))
def required(kind):return frozenset(("商品ID","透明素材图链接")) if kind=="material" else REQUIRED
DOWNLOAD=re.compile(r'^\s*下载\s*Excel\s*$',re.I)
def parse_records(matrix,empty=False):
    # The action between fields and status may have an empty heading.
    header=None
    out={}
    for raw in matrix:
        cells=[compact(x) for x in raw]
        if all(k in cells for k in ('记录ID','导出范围','导出内容','状态')):
            if header is not None:raise ValueError('检测到多份导出列表，请手动核对')
            header=[re.sub(r'[↑↓⇅↕▲▼]+$','',v) for v in cells]
            if any(header.count(k)!=1 for k in HEAD):
                raise ValueError('导出记录表头与预期不符，请核对掌柜页面')
            continue
        if not header or not cells:continue
        if len(cells)==1 and cells[0] in ('暂无数据','暂无记录','暂无导出记录','暂无相关数据'):
            empty=True
            continue
        if len(cells)<9:continue
        # The five identity/data columns precede optional controls. Read the last four from the right.
        left=[header.index(k) for k in HEAD[:5]]
        right=[len(cells)-len(header)+header.index(k) for k in HEAD[-4:]]
        if max(left)>=min(right) or len(cells)<len(header)-1 or len(cells)>len(header)+1:
            raise ValueError('导出记录列数变化，请核对掌柜页面')
        rid,stamp,owner,scope,cols,status,count,failed,action=[cells[i] for i in left+right]
        if not re.fullmatch('[0-9]+',rid) or rid in out:
            raise ValueError('记录 ID 缺失或重复，请在掌柜核对')
        if not out and header[0]=='#' and cells[0]!='1':
            raise ValueError('请切回按导出时间倒序的第一页')
        if not re.match(r'20\d\d[-/]\d{1,2}[-/]\d{1,2}',stamp):
            raise ValueError('未能识别导出记录，请检查日期列')
        if not owner or not scope or not cols:raise ValueError('导出记录信息不完整')
        out[rid]=Record(rid,raw[left[2]].strip(),scope.replace(',',''),
            frozenset(re.split(r'[/、,;|]+',cols)),status,count.replace(',',''),failed.replace(',',''),action)
    if not header or (not out and not empty):
        raise ValueError('无法确认导出记录列表，请先在掌柜检查登录及记录加载情况')
    if out and int(next(iter(out)))!=max(map(int,out)):
        raise ValueError('请将导出记录按最新时间排在前面')
    return out

def records(page):
    # Read all cells in one DOM snapshot, including split header/body tables.
    rows=page.locator('tr:visible,[role=row]:visible').evaluate_all("""rows =>
        rows.map(r=>Array.from(r.children)
          .filter(c=>c.matches('th,td,[role=columnheader],[role=cell],[role=gridcell]'))
          .map(c=>c.innerText.trim()))""")
    empty=page.get_by_text(re.compile(r'^\s*共\s*0\s*条\s*$')).count()==1
    return parse_records(rows,empty)

def matches(r,n,operator,kind="sku"):
    return (r.scope==f'指定商品{n}个' and required(kind)==r.columns
            and (not operator or r.owner==operator))

def choose(old,current,n,operator,locked,kind="sku"):
    high=max(map(int,old),default=-1)
    possible=[r for rid,r in current.items() if int(rid)>high and matches(r,n,operator,kind)]
    if len(possible)>1:raise ValueError('多条新记录符合本批，请按操作人和记录 ID 手动核对下载')
    if locked:
        r=current.get(locked.rid)
        if not r:return None
        if r.owner!=locked.owner or r.scope!=locked.scope or r.columns!=locked.columns:
            raise ValueError('本条记录信息变化，请手动核对下载')
        return r
    if not possible:return None
    if len(old)>1 and not old.keys() & current.keys():
        raise ValueError('导出列表已整体变化，请核对后手动下载')
    return possible[0]

def ready(r,n):
    if r.failed.isdecimal() and int(r.failed)>0:raise ValueError('存在导出失败的商品，请核对记录')
    if r.status in ('运行中','排队中','等待中','待运行','处理中','生成中','导出中','准备中'):return False
    if r.status!='已完成':raise ValueError('导出状态为「'+r.status[:20]+'」，请到掌柜核对')
    if r.failed!='0' or r.count!=str(n):
        raise ValueError('已完成，但成功数量或失败数不符，请手动核对')
    return bool(DOWNLOAD.fullmatch(r.action))

def click_download(page,rid):
    # Bind the locator to an exact record cell, never to a changing row index.
    cell=page.locator('td,[role=cell],[role=gridcell]').filter(has_text=re.compile(r'^\s*'+re.escape(rid)+r'\s*$'))
    row=page.locator('tr:visible,[role=row]:visible').filter(has=cell).filter(has_text='已完成')
    if row.count()!=1:raise ValueError('下载行已变化，请按记录 ID 手动下载')
    link=row.get_by_text(DOWNLOAD)
    if link.count()!=1 or not link.is_visible() or not link.is_enabled():
        raise ValueError('未识别唯一的「下载Excel」，请手动下载')
    if not trusted(page.url):raise ValueError('已离开批量导出商品页')
    link.click(timeout=4500)

def confirmation_details(text,n,kind="sku"):
    text=unicodedata.normalize('NFKC',text)
    m=re.search(r'导出范围中有\s*([\d,]+)\s*个商品[，,]\s*预计将消耗\s*([\d,]+)\s*个?\s*API\s*点数',text,re.I)
    c=re.search(r'导出内容\s*[:：]\s*([^\n]+)',text)
    if not m or not c or '确定要导出吗' not in text:raise ValueError('无法识别二次确认内容，请人工核对')
    if int(m[1].replace(',',''))!=n:raise ValueError('弹窗商品数量与本批不符，未确认导出')
    cols=frozenset(re.split(r'[/、,;|]+',compact(c[1])))
    if required(kind)!=cols:raise ValueError('弹窗字段与任务要求不符，未确认导出')
    return int(m[2].replace(',',''))

def confirm_export(page,n,update,kind="sku"):
    # Locate the smallest visible ancestor containing the specific cost prompt and both actions.
    prompt=page.get_by_text(re.compile(r'导出范围中有.*个商品.*预计将消耗',re.S))
    prompt.first.wait_for(state='visible',timeout=15000)
    p=unique(prompt,'导出点数确认提示')
    p.evaluate(r"""e=>{for(const x of document.querySelectorAll('[data-wb-confirm]'))x.removeAttribute('data-wb-confirm');
      for(let a=e,i=0;a&&i<9;a=a.parentElement,i++){
        let t=a.innerText||'';
        if(t.length>2000)break;
        if(t.includes('导出内容')&&t.includes('确定要导出吗')&&t.includes('取消')&&t.includes('确定')){a.setAttribute('data-wb-confirm','1');break;}
      }}""")
    panel=unique(page.locator('[data-wb-confirm="1"]:visible'),'导出确认弹窗')
    points=confirmation_details(panel.inner_text(),n,kind)
    unique(panel.get_by_text('取消',exact=True),'弹窗取消')
    button=unique(panel.get_by_text('确定',exact=True),'弹窗确定')
    if not trusted(page.url) or not button.is_enabled():raise ValueError('确认按钮不可用或已离开掌柜')
    update(f'已核对 {n} 个商品，预计消耗 {points} API 点数，正在二次确认')
    button.click(timeout=5000)
    # The progress modal may replace the confirmation in the same container.
    prompt.first.wait_for(state='hidden',timeout=15000)

def progress_popup(page,n,update):
    # Find the visible close control first; scope completion checks to its own dialog.
    for frame in page.frames:
        for close in frame.get_by_text(re.compile(r'^\s*关闭\s*窗口\s*$')).all():
            if not close.is_visible():continue
            panel=close.locator("xpath=ancestor::*[contains(., '任务进度') and contains(., '导出提示')][1]")
            if panel.count()!=1:continue
            text=panel.inner_text()
            m=re.search(r'已完成\s*[，,]\s*共有\s*([\d,]+)\s*个商品\s*[，,]\s*成功导出\s*([\d,]+)\s*个',text)
            if not m or '导出成功' not in text:
                update('等待掌柜任务进度');return True
            if any(int(v.replace(',',''))!=n for v in m.groups()):raise ValueError('弹窗成功数量不符，未下载')
            # Completion text and counts are authoritative; percentage may be rendered graphically.
            if not close.is_enabled():return True
            update('掌柜导出成功，正在关闭任务进度窗口')
            close.click(timeout=5000)
            close.wait_for(state='hidden',timeout=10000)
            panel.wait_for(state='hidden',timeout=10000)
            update('任务窗口已关闭，正在定位导出记录')
            return 'closed'
    for frame in page.frames:
        if any(x.is_visible() for x in frame.get_by_text(re.compile(r'^任务进度')).all()):
            update('已识别任务进度，等待关闭窗口按钮');return True
    return False

def run(page,ids,submit,update,received,operator='',on_record=None,kind='sku'):
    verified=fill(page,ids,kind)
    if not submit:
        update('已填入 '+str(len(ids))+' 个商品，未点击开始导出。请核对范围及导出列。')
        return
    if not verified:raise ValueError('无法核实确定后的指定商品数量，已停在导出前。请在掌柜页核对后手动导出')
    old=records(page)
    if received():raise ValueError('已收到文件，已停止提交，请核对最近导出')
    fields(page,False,kind)
    update('正在提交，一次点击后只查询结果')
    txt(page,'开始导出').click(timeout=5000)
    if received():return
    confirm_export(page,len(ids),update,kind)
    update('已二次确认，等待本批新记录，请勿重复提交')
    locked=None
    n=len(ids)
    for tick in range(60):
        page.wait_for_timeout(3000)
        if received():return
        if not trusted(page.url):break
        popup=progress_popup(page,n,update)
        if popup is True:continue
        if popup=='closed' or tick%2==0:
            link=page.get_by_text(re.compile(r'^\s*刷新记录\s*$'))
            if link.count()==1 and link.is_visible() and link.is_enabled():
                link.click(timeout=2400)
                page.wait_for_timeout(600)
        if received():return
        if not trusted(page.url):break
        try:current=records(page)
        except ValueError:
            if tick%2==0:continue  # allow the table to render again
            raise
        row=choose(old,current,n,operator,locked,kind)
        if not row:continue
        first=locked is None
        if first:
            locked=row
            if on_record:on_record(row.rid)
        if not ready(row,n):
            update('正在等待下载链接' if row.status=='已完成' else f'{row.status} · 本批 {n} 个商品')
            continue
        # Observe the same task twice even if it completed immediately.
        if first:
            update('已完成，正在复查记录')
            continue
        update('已完成，正在下载 Excel')
        if received():return
        click_download(page,row.rid)
        for _ in range(40):
            if received():return
            page.wait_for_timeout(500)
        break
    if not received():update('未确认下载，请核对掌柜导出记录和操作人，在原标签页手动下载，勿重复提交')

def resume_download(page,ids,record_id,operator,update,received,kind="sku"):
    """Download only an already identified record; never submit a new export."""
    if not trusted(page.url):raise ValueError('请先登录掌柜')
    n=len(ids)
    for tick in range(20):
        if received():return
        popup=progress_popup(page,n,update)
        if popup is True:page.wait_for_timeout(2000);continue
        link=page.get_by_text(re.compile(r'^\s*刷新记录\s*$'))
        if link.count()==1 and link.is_visible() and link.is_enabled():link.click(timeout=2400);page.wait_for_timeout(600)
        row=records(page).get(record_id)
        if not row or not matches(row,n,operator,kind):raise ValueError('未找到原记录或记录信息不符，请手动核对，勿重新提交')
        if ready(row,n):
            update('恢复下载记录 '+record_id);click_download(page,record_id)
            for _ in range(40):
                if received():return
                page.wait_for_timeout(500)
            break
        page.wait_for_timeout(2000)
    if not received():update('恢复下载尚未确认，请核对原记录，勿重复提交')
