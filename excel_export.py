"""Render registration files in the local HTTP request thread. No network access."""
import io, re, posixpath, math
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from openpyxl.utils import get_column_letter as letter, column_index_from_string as colnum
from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell

GUIDE=re.compile(r'输入示例|填写示例|填报说明|填写说明|请填写|请输入|单位[:：]|非必填|必填项|示例[:：]|如不填|非必选|不得超过|不允许|请根据|支持输入|请注意')
def instruction(cells):
    texts=[str(x).strip() for x in cells if x is not None and str(x).strip()]
    if not texts:return False
    if any(GUIDE.search(t) or (len(t)>=24 and re.search('请|填写|示例|数量|库存|金额|输入|提交|要求|范围|活动',t)) for t in texts):return True
    return any(t in ('必填','选填','可选','说明','填写要求','非必填','必选') for t in texts)

def xml(b):
    root=ET.fromstring(b,ET.XMLParser(resolve_entities=False,no_network=True,load_dtd=False))
    if root.getroottree().docinfo.doctype:raise ValueError('请使用无外部声明的原始模板')
    return root

def sheet_path(z,name):
    book=xml(z.read('xl/workbook.xml'))
    rels=xml(z.read('xl/_rels/workbook.xml.rels'))
    for sheet in book.findall('.//{*}sheet'):
        if sheet.get('name')!=name:continue
        rid=next((v for k,v in sheet.attrib.items() if k.endswith('}id')),None)
        for rel in rels:
            if rid and rel.get('Id')==rid and rel.get('Type','').endswith('/worksheet'):
                path=posixpath.normpath(posixpath.join('xl',rel.get('Target',''))).lstrip('/')
                if path.startswith('xl/worksheets/') and path in z.namelist():return path
    raise ValueError('找不到已绑定的工作表，请重新核对模板')

def text_of(cell,shared):
    if cell.get('t')=='inlineStr':return ''.join(x.text or '' for x in cell.iterfind('.//{*}t'))
    v=cell.findtext('{*}v','')
    if cell.get('t')=='s' and v:return shared[int(v)]
    return v

def index(cell):
    return colnum(re.match(r'[A-Z]+',cell.get('r',''))[0])-1

def match_header(data,z,spec):
    # Match the original header itself, so blank and hidden rows do not shift writes.
    shared=[]
    if 'xl/sharedStrings.xml' in z.namelist():
        shared=[''.join(t.text or '' for t in si.iterfind('.//{*}t')) for si in xml(z.read('xl/sharedStrings.xml')).findall('{*}si')]
    norm=lambda x:re.sub(r'\s+','',str(x or '')).lower()
    expected={i:norm(v) for i,v in enumerate(spec['header']) if norm(v)}
    if not expected:raise ValueError('未识别到模板列名')
    head=0
    for row in data.iterfind('{*}row'):
        n=int(row.get('r'))
        vals={index(c):text_of(c,shared).strip() for c in row.iterfind('{*}c')}
        if not any(vals.values()):continue
        if not head:
            if all(norm(vals.get(k))==v for k,v in expected.items()):
                head=n
                start=n+1
            elif n>100:break
            continue
        if instruction(vals.values()):
            start=n+1
            continue
        break
    if not head:raise ValueError('模板原始表头与绑定记录不一致，请重新绑定原始模板')
    return start

def count_rows(rows,notify):
    n=len(rows);step=max(1,math.ceil(n/65))
    for i,row in enumerate(rows):
        yield i,row
        if (i+1)%step==0 or i==n-1:notify(18+int(64*(i+1)/n),f'写入数据  {i+1:,} / {n:,} 行')

def standard(spec,rows,cols,notify):
    wb=Workbook(write_only=True)
    ws=wb.create_sheet(spec['sheet'])
    def line(values):
        for v in values:
            if isinstance(v,str):
                c=WriteOnlyCell(ws,value=v);c.data_type='s';yield c
            else:yield v
    for row in spec['prefix']:ws.append(list(line(row)))
    for _,row in count_rows(rows,notify):
        values=[None]*(max(cols)+1)
        for i,c in enumerate(cols):
            if c>=0:values[c]=row[i]
        ws.append(list(line(values)))
    notify(86,'正在打包工作簿')
    out=io.BytesIO();wb.save(out);wb.close()
    return out.getvalue()

def render(spec,raw,notify):
    rows=spec['rows'];cols=spec['columns'];ids=set(spec['ids'])
    active={c for c in cols if type(c) is int and c>=0}
    if not rows or len(rows)>500000 or not active or max(active)>=16384 or len(cols)>20 or len(active)!=sum(c>=0 for c in cols):
        raise ValueError('导出行数或模板列设置无效')
    if not all(len(r)==len(cols) for r in rows):raise ValueError('数据与导出列数不一致')
    if spec.get('limit') and len({str(r[0]) for r in rows})>spec['limit']:
        raise ValueError(f"超过平台单批商品上限 {spec['limit']}，请分批筛选后导出")
    rule=spec.get('rule')
    if rule:
        if rule not in {f'{p}-{m}' for p,normal in [('yk','yk'),('jt','jt')] for m in (normal,'jhs','lm','hy')}:raise ValueError('未知报名规则')
        sku=rule.startswith('jt-');seen=set()
        for r in rows:
            key=tuple(str(v or '').strip() for v in r[:2 if sku else 1])
            if not all(key) or key in seen:raise ValueError('空或重复商品ID/SKU')
            seen.add(key)
            price=r[2 if sku else 1]
            if type(price) not in (int,float) or not math.isfinite(price) or price<=0:raise ValueError('活动价无效')
            if rule.endswith(('-jhs','-lm','-hy')):
                i=(6 if rule.endswith('-lm') else 5) if sku else (3 if rule.endswith('-jhs') else 2)
                d=r[i]
                if type(d) not in (int,float) or not math.isfinite(d) or not 0<d<=price:raise ValueError('立减金额异常，请核对货表')
    notify(8,'正在核对模板与列设置')
    if not raw:return standard(spec,rows,cols,notify)
    with ZipFile(io.BytesIO(raw)) as z:
        if sum(f.file_size for f in z.infolist())>320*1024*1024 or len(z.infolist())>5000:
            raise ValueError('模板解压后过大，请使用官方空白模板')
        path=sheet_path(z,spec['sheet'])
        root=xml(z.read(path));ns='{'+ET.QName(root).namespace+'}'
        data=root.find(ns+'sheetData')
        if data is None:raise ValueError('模板缺少工作表数据')
        start=match_header(data,z,spec)
        last=start+len(rows)-1
        if last>1048576:raise ValueError('超出 Excel 工作表行数，请分批导出')
        notify(16,f'已保留前 {start-1} 行，从第 {start} 行写入')
        # Index once. Avoid scanning every row for each new cell.
        by_row={int(r.get('r')):r for r in data.iterfind(ns+'row')}
        sample=by_row.get(start)
        styles={index(c):c.get('s') for c in sample.iterfind(ns+'c')} if sample is not None else {}
        for n,r in by_row.items():
            if n<start:continue
            for c in r.iterfind(ns+'c'):
                if spec.get('category') or index(c) in active:
                    c[:] = [];c.attrib.pop('t',None)
        col_letters={i:letter(i+1) for i in active}
        for x,values in count_rows(rows,notify):
            n=start+x;r=by_row.get(n)
            if r is None:
                r=ET.Element(ns+'row',r=str(n));by_row[n]=r
            cells={index(c):c for c in r.iterfind(ns+'c')}
            added=False
            for i,col in enumerate(cols):
                val=values[i]
                if col<0 or val is None or val=='':continue
                c=cells.get(col)
                if c is None:
                    c=ET.Element(ns+'c',r=col_letters[col]+str(n));cells[col]=c;added=True
                    if styles.get(col) is not None:c.set('s',styles[col])
                if i in ids or isinstance(val,str):
                    c.set('t','inlineStr')
                    ET.SubElement(ET.SubElement(c,ns+'is'),ns+'t').text=str(val)
                else:
                    if not math.isfinite(val):raise ValueError('存在无效价格')
                    ET.SubElement(c,ns+'v').text=str(val)
            if added:r[:]=[cells[i] for i in sorted(cells)]+[e for e in r if e.tag!=ns+'c']
        data[:]=[by_row[i] for i in sorted(by_row)]
        dim=root.find(ns+'dimension')
        if dim is not None:
            old=dim.get('ref','A1').split(':')[-1]
            match=re.fullmatch(r'([A-Z]+)(\d+)',old)
            maxc=max(max(active)+1,colnum(match[1]) if match else 1)
            maxr=max(last,max(by_row),int(match[2]) if match else 1)
            dim.set('ref',f'A1:{letter(maxc)}{maxr}')
        notify(85,'正在保存工作表与原有格式')
        payload=ET.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)
        out=io.BytesIO()
        notify(90,'正在压缩 Excel 文件')
        with ZipFile(out,'w',compression=ZIP_DEFLATED,compresslevel=2) as dest:
            for f in z.infolist():
                dest.writestr(f.filename,payload if f.filename==path else z.read(f))
        return out.getvalue()
