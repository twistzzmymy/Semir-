"""Read-only QianNiu collection; conservative DOM extraction, no guessed IDs."""
import re
from datetime import datetime,timezone,timedelta
from urllib.parse import urljoin,urlsplit,parse_qs
BASE='https://myseller.taobao.com/home.htm/starb/tmc-next/sale/seller/'
URLS=[BASE+'homepage.htm?homeTab=home','https://myseller.taobao.com/home.htm/qn-jhs-bybt-seller/bybt']
TZ=timezone(timedelta(hours=8))
def normalize(row):
    url=urljoin(BASE,row['团链']); u=urlsplit(url); q=parse_qs(u.query)
    if u.scheme!='https' or u.netloc!='myseller.taobao.com':raise ValueError('团链域名错误')
    attr=row['属性']; keys=('campaignId','signRecordId','unitedActivityId') if attr=='类目' else ('signRecordId','puCode','processId')
    if attr not in ('类目','百亿') or any(len(q.get(k,[]))!=1 or not re.fullmatch(r'[A-Za-z0-9_-]+',q[k][0]) for k in keys):raise ValueError('团链要素不完整')
    if attr=='百亿' and q['puCode'][0]!='itemApply':raise ValueError('团链类型错误')
    if not u.path.startswith(urlsplit(BASE).path) or u.path.rsplit('/',1)[-1]!=('item.htm' if attr=='类目' else 'apply.htm'):raise ValueError('团链路径错误')
    start,end=[datetime.strptime(row[k],'%Y-%m-%d %H:%M:%S') for k in ('开始','结束')]
    if end<start or not row['名称'].strip():raise ValueError('活动时间或名称错误')
    return dict(id=q['signRecordId'][0],name=row['名称'].strip(),kind=attr,start=str(start),end=str(end),url=url)
def merge(app,payload,store):
    if not store or payload.get('store')!=store or payload.get('store_verified') is not True or payload.get('popup_handled') is not True:raise ValueError('店铺或弹窗未通过校验')
    rows=[normalize(r) for r in payload['activities']]
    if not rows:raise ValueError('未取得有效活动，保留历史记录')
    with app.lock:
        old=app.get('qn_records') or {}; bucket=old.get(store,{})
        for r in rows:bucket[r['id']]=r
        old[store]=bucket;app.put('qn_records',old)
    return len(rows)
JS=r'''() => Array.from(document.querySelectorAll('a[href]')).filter(a=>a.getClientRects().length).map(a=>{let p=a;for(let i=0;i<5&&p;i++,p=p.parentElement){let t=p.innerText||'';let dates=t.match(/20\d\d[-/]\d{1,2}[-/]\d{1,2}\s+\d{2}:\d{2}(?::\d{2})?/g)||[];if(dates.length===2&&t.length<700)return {url:a.href,text:t,dates};}return null}).filter(Boolean)'''
def collect(browser,store):
    browser.execute('mj','open',dict(url=__import__('maij').URL)) if browser.context is None else None
    page=browser.pages.get('qn') or browser.chrome.adopt('qn','myseller.taobao.com')
    if not page or page.is_closed():page=browser.context.new_page();browser.pages['qn']=page;browser.assigned.add(page)
    rows=[];warnings=[]
    for idx,url in enumerate(URLS):
        page.goto(url,wait_until='domcontentloaded',timeout=45000);page.bring_to_front();page.wait_for_timeout(2500)
        if urlsplit(page.url).hostname!='myseller.taobao.com':raise ValueError('请在专用 Chrome 登录千牛后重试')
        for frame in page.frames:
            if urlsplit(frame.url).hostname!='myseller.taobao.com':continue
            for label in ('我知道了','稍后再说','跳过','关闭'):
                loc=frame.get_by_role('button',name=label,exact=True)
                if loc.count()==1 and loc.is_visible():loc.click(timeout=3000)
        if any(f.locator('[role=dialog]:visible, [aria-modal=true]:visible').count() for f in page.frames):raise ValueError('存在未关闭弹窗，请处理后重试')
        if not any(f.get_by_text(store,exact=True).count() and any(x.is_visible() for x in f.get_by_text(store,exact=True).all()) for f in page.frames if urlsplit(f.url).hostname=='myseller.taobao.com'):raise ValueError('未能核实店铺名称，请核对店铺及页面')
        found=0
        for f in page.frames:
            if urlsplit(f.url).hostname!='myseller.taobao.com':continue
            for a in f.evaluate(JS):
                lines=[s.strip() for s in a['text'].splitlines() if s.strip()]; name=next((s for s in lines if re.search('百亿补贴' if idx else '双11|双12|双旦|超级88|年货节',s) and not re.search('超级立减|天天特价|主题营销',s)),None)
                if not name:continue
                try:
                    dates=[datetime.fromisoformat(s.replace('/','-')).strftime('%Y-%m-%d %H:%M:%S') for s in a['dates']]
                    r=dict(属性='百亿' if idx else '类目',名称=name,开始=dates[0],结束=dates[1],团链=a['url']);normalize(r);rows.append(r);found+=1
                except (ValueError,KeyError):continue
        if not found:warnings.append(('百亿' if idx else '类目')+'未识别有效团链，可能需进入详情页核实')
    n=merge(browser.app,dict(store=store,store_verified=True,popup_handled=True,activities=rows),store)
    return f'已读取 {n} 条候选活动；'+('；'.join(warnings) if warnings else '仅采集可核验团链，非完整性保证')

# V6.1: card-first discovery. Missing fields remain unknown, never zero.
import hashlib
from urllib.parse import urlencode
CARD_JS=r'''() => {const out=[];for(const b of document.querySelectorAll('a,button,[role=button]')){if(!b.getClientRects().length||! /^(立即报名|查看详情|继续报名|查看团|报名)$/.test((b.innerText||'').trim()))continue;let p=b.parentElement;for(let i=0;p&&i<7;i++,p=p.parentElement){const t=(p.innerText||'').trim();if(t.length>850)break;if(/官方大促|超级立减|百亿补贴|行业大型|平台大型/.test(t)&&/可报名|报名中|售卖中|报名截止|长期活动|查看团/.test(t)){const lines=t.split(/\n+/).map(x=>x.trim()).filter(Boolean);const name=lines.find(x=>/年货节|双12|双旦|焕新|超级立减|百亿补贴|双11|大促|服饰/.test(x)&&! /^(官方大促|平台大型|行业大型|超级立减|百亿补贴)$/.test(x))||lines.find(x=>/超级立减|百亿补贴/.test(x));if(name)out.push({name,text:t,href:b.closest('a[href]')?.href||'',links:[...p.querySelectorAll('a[href]')].map(a=>a.href)});break;}}}return out;}'''
IDENTITY_JS=r'''(store)=>{const norm=s=>(s||'').replace(/\s/g,'').trim();const candidates=[];for(const e of document.querySelectorAll('body *')){const r=e.getBoundingClientRect();if(!r.width||!r.height||r.top<0||r.top>130||r.left<innerWidth*.55)continue;for(const s of [e.innerText,e.title,e.getAttribute('aria-label')]){if(s&&s.length<100){if(norm(s)===norm(store))return {ok:true,seen:store};if(/旗舰|专卖店|专营店/.test(s))candidates.push(s.trim());}}}return {ok:false,seen:[...new Set(candidates)].slice(0,6).join(' / ')};}'''
DETAIL_JS=r'''() => ({text:document.body.innerText,urls:[location.href,...Array.from(document.querySelectorAll('a[href]'),a=>a.href),...performance.getEntriesByType('resource').map(e=>e.name)]})'''
def classify(text):
    if re.search('大促自动报名|天天特价|一键报名',text) and not re.search('年货节|双12|双旦|焕新|超级立减|百亿补贴',text):return '待核实'
    if '百亿补贴' in text:return '百亿补贴'
    if '超级立减' in text:return '超级立减'
    if '行业大型' in text or re.search('服饰.*焕新|保暖焕新',text):return '行业大型活动'
    if '平台大型' in text or re.search('年货节|双12|双旦|双11|超级88|618',text):return '平台大型活动'
    return '待核实'
def metrics(text):
    result={}
    for key,labels in {'submitted':'已报名商品|已报名','pending':'待审核商品|待审核','approved':'审核通过|报名成功','failed':'审核不通过|审核失败|报名失败'}.items():
        hits=set(int(x.replace(',','')) for x in re.findall(r'(?:'+labels+r')\s*[：:（(]?\s*([\d,]+)(?![\d,])',text))
        result[key]=next(iter(hits)) if len(hits)==1 else None
    return result
def details(text):
    out={}
    for key,labels in {'start':'活动开始时间|售卖开始时间','end':'活动结束时间|售卖结束时间','deadline':'报名截止时间|商家报名截止时间'}.items():
        m=re.search(r'(?:'+labels+r')\s*[:：]?\s*(20\d\d[-/.年]\d{1,2}[-/.月]\d{1,2}日?(?:\s+\d{1,2}:\d{2}(?::\d{2})?)?)',text)
        if m:
            s=re.sub('[/.年月]','-',m[1]).replace('日','');out[key]=s
    return out
def links_for(urls,kind,detail_url):
    q=parse_qs(urlsplit(detail_url).query);c=q.get('campaignId',[''])[0];u=q.get('unitedActivityId',[''])[0];out=set()
    for url in urls:
        p=urlsplit(url);a=parse_qs(p.query);s=a.get('signRecordId',[''])[0]
        if not re.fullmatch('[A-Za-z0-9_-]+',s):continue
        if kind in ('百亿补贴','超级立减'):
            if p.hostname!='myseller.taobao.com' or not p.path.endswith('/apply.htm') or a.get('puCode')!=['itemApply']:continue
            proc=a.get('processId',[''])[0]
            if re.fullmatch('[A-Za-z0-9_-]+',proc):out.add(BASE+'apply.htm?'+urlencode(dict(signRecordId=s,puCode='itemApply',processId=proc)))
        elif c and (u or a.get('unitedActivityId')) and (not u or a.get('unitedActivityId')==[u]) and ((p.hostname=='sale.taobao.com' and p.path.endswith('/signRecord/buildItemApplyInfo.do')) or (p.hostname=='myseller.taobao.com' and p.path.endswith('/item.htm') and a.get('campaignId')==[c])):
            group=a.get('unitedActivityId',[''])[0]
            if all(re.fullmatch('[A-Za-z0-9_-]+',v) for v in (c,group)):out.add(BASE+'campaign/item.htm?'+urlencode(dict(campaignId=c,signRecordId=s,unitedActivityId=group)))
    return sorted(out)
def close_known(page):
    for f in page.frames:
        for d in f.locator('[role=dialog]:visible,[aria-modal=true]:visible,.ant-modal:visible,.next-dialog:visible').all():
            if not re.search('营销活动AI助手|全新上线|升级通知|操作引导',d.inner_text()):continue
            for sel in ('[aria-label="Close"]','[aria-label="关闭"]','.ant-modal-close','.next-dialog-close','button:has-text("关闭")'):
                l=d.locator(sel)
                if l.count()==1 and l.is_visible():l.click(timeout=2500);break
    if any(f.locator('[role=dialog]:visible,[aria-modal=true]:visible,.ant-modal:visible,.next-dialog:visible').count() for f in page.frames):raise ValueError('存在未关闭弹窗，请人工处理后重试')
def collect(browser,store):
    browser.chrome.start()
    page=browser.pages.get('qn') or browser.chrome.adopt('qn','myseller.taobao.com')
    if not page or page.is_closed():page=browser.context.new_page();browser.pages['qn']=page;browser.assigned.add(page)
    rows=[];warnings=[]
    try:
        for idx,url in enumerate(URLS):
            page.goto(url,wait_until='domcontentloaded',timeout=45000);page.bring_to_front()
            if urlsplit(page.url).hostname!='myseller.taobao.com':raise ValueError('请登录千牛')
            page.wait_for_timeout(3500);close_known(page)
            identity=page.evaluate(IDENTITY_JS,store)
            if not identity['ok']:raise ValueError('店铺核验失败：配置 '+store+'；识别 '+(identity['seen'] or '未读取到顶部店铺名称'))
            if not idx:
                tab=page.get_by_text('全部活动',exact=True)
                visible=[x for x in tab.all() if x.is_visible()]
                if not visible:raise ValueError('未找到全部活动入口')
                visible[0].click(timeout=5000);page.wait_for_timeout(1800)
            cards=[]
            for f in page.frames:
                if urlsplit(f.url).hostname=='myseller.taobao.com':cards.extend(f.evaluate(CARD_JS))
            seen=set()
            for card in cards:
                name=card['name'];kind=classify(name);
                if kind=='待核实' or (idx and kind!='百亿补贴') or (not idx and kind=='百亿补贴'):continue
                signature=(name,tuple(sorted(card['links'])),card['href'])
                if signature in seen:continue
                seen.add(signature);text=card['text'];base=dict(name=name,kind=kind,platform_status=next((s for s in ('可报名','报名中','售卖中','报名结束') if s in text),'未知'),card_text=text,**metrics(text),**details(text));base.update(start=base.get('start',''),end=base.get('end',''))
                urls=card['links']+[card['href']];links=[]
                # Only navigate observed detail URLs; never click a submission control.
                candidates=[x for x in urls if urlsplit(x).hostname=='myseller.taobao.com' and urlsplit(x).path.endswith(('/campaign/index.htm','/activity_detail.htm'))]
                for target in dict.fromkeys(candidates):
                    d=browser.context.new_page()
                    try:
                        d.goto(target,wait_until='domcontentloaded',timeout=30000);d.wait_for_timeout(3000);close_known(d)
                        if urlsplit(d.url).hostname!='myseller.taobao.com':continue
                        info=d.evaluate(DETAIL_JS);links.extend(links_for(info['urls'],kind,d.url));base.update(details(info['text']));base.update({k:v for k,v in metrics(info['text']).items() if v is not None})
                    except Exception as e:warnings.append(name+'详情失败：'+str(e)[:120])
                    finally:d.close()
                if kind in ('百亿补贴','超级立减'):links.extend(links_for(urls,kind,url))
                for link in sorted(set(links)) or ['']:
                    rid=parse_qs(urlsplit(link).query).get('signRecordId',['pending_'+hashlib.sha256((kind+name).encode()).hexdigest()[:20]])[0]
                    rows.append(dict(base,id=rid,url=link))
                if not links:warnings.append(name+'团链待补全')
            if not seen:warnings.append(('百亿补贴' if idx else '全部活动')+'未识别目标卡片')
    except Exception:
        try:page.screenshot(path=str(browser.app.folder('reports')/('qn_error_'+datetime.now(TZ).strftime('%Y%m%d_%H%M%S')+'.png')))
        except Exception:pass
        raise
    if not rows:raise ValueError('未采集到目标活动；保留历史记录。'+'；'.join(warnings))
    with browser.app.lock:
        old=browser.app.get('qn_records') or {};bucket=old.get(store,{})
        for r in rows:
            if r['url']:
                for k,v in list(bucket.items()):
                    if k.startswith('pending_') and v.get('name')==r['name'] and v.get('kind')==r['kind']:bucket.pop(k)
            elif any(v.get('name')==r['name'] and v.get('kind')==r['kind'] and v.get('url') for v in bucket.values()):continue
            prior=bucket.get(r['id'],{});bucket[r['id']]={**prior,**{k:v for k,v in r.items() if v is not None and v!=''}};bucket[r['id']].setdefault('url','');bucket[r['id']].setdefault('start','');bucket[r['id']].setdefault('end','')
        old[store]=bucket;browser.app.put('qn_records',old)
    return f'采集 {len(rows)} 条候选记录；'+('；'.join(warnings) or '已完成候选采集，未验证列表完整性')
