"""Local fixtures only. Does not contact DingTalk, SYCM or seller accounts."""
import unittest, tempfile, json, base64, io, time
from pathlib import Path
from unittest.mock import patch
import openpyxl
import app
from reports import *
from browser_tasks import now,today,timedelta
class Workflow(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.w=app.Workbench(self.root,dict(robot='bot0',key='client',secret='test'))
        self.bot=self.w.bot
        self.d=(now().date()-timedelta(days=1)).isoformat()
        self.file=self.root/'exports'/'sample.xlsx'
        w=openpyxl.Workbook()
        w.active.append(['说明'])
        w.active.append(['统计日期','全店支付金额（元）','聚划算支付金额'])
        w.active.append([self.d,1000,215.30]);w.save(self.file);w.close()
    def tearDown(self):
        self.w.db.close()
        self.tmp.cleanup()
    def test_save_paths59(self):
        paths={k:str(self.root/'custom'/k) for k in self.w.paths()}
        self.w.action(dict(action='save-paths',paths=paths))
        a=self.w.archive('output','test.xlsx',b'one');b=self.w.archive('output','test.xlsx',b'two')
        self.assertNotEqual(a,b);self.assertEqual(Path(a).read_bytes(),b'one')
        self.assertEqual(Path(b).read_bytes(),b'two')
        self.assertEqual(self.w.paths(),paths)
        with self.assertRaises(ValueError):self.w.archive('output','../bad.xlsx',b'x')
        with self.assertRaises(ValueError):self.w.action(dict(action='save-paths',paths={**paths,'middle':'relative'}))
        self.assertEqual(self.w.paths(),paths)
        self.w.ingest('mj',self.file)
        self.assertEqual(self.w.db.execute('select path from file_paths').fetchone()[0],str(self.file.resolve()))
    def event(self,text,**kw):
        msg=dict(robotCode='bot0',msgtype='text',conversationType='2',isInAtList=True,conversationId='grp',senderStaffId='u1',msgId=app.tag(),text={'content':text},sessionWebhook='https://oapi.dingtalk.com/robot/sendBySession?session=fixture',sessionWebhookExpiredTime=int(time.time()*1000)+100000)
        msg.update(kw)
        return self.bot.receive(msg)
    def test_reports(self):
        self.w.ingest('shop',self.file)
        self.assertEqual(self.w.metrics(),[])
        other=self.root/'exports'/'jhs.csv'
        other.write_text('日期,聚划算支付金额\n2020-01-08,1000\n',encoding='gb18030')
        self.w.ingest('jhs',other)
        self.assertEqual(self.w.metrics(),[])
        self.w.ingest('jhs',self.file)
        self.assertEqual(self.w.metrics(),[dict(date=self.d,all_pay=1000,jhs_pay=215.30,penetration_rate=21.53)])
        self.assertEqual(combine({'1':0,'2':100,'3':20},{'1':0,'2':101,'3':5},'3'),[])
        other.write_text('日期,聚划算支付金额\n2020-01-08,1000\n2020-01-08,2000\n')
        with self.assertRaises(ValueError):self.w.ingest('jhs',other)
        self.assertEqual(len(self.w.metrics()),1)
    def test_browser(self):
        with self.assertRaises(ValueError):check_url('mj',BASE['mj']+'?code=test&state=')
        with self.assertRaises(ValueError):check_url('mj','https://example.com/')
        self.assertEqual(check_url('mj',BASE['mj']),BASE['mj'])
        c=app.defaults('shop')
        c.update(steps='昨日\n导出',auto=True,time='00:00')
        self.w.action(dict(action='configure',config=c,k='shop'))
        br=self.w.browser
        br.schedule();br.schedule()
        self.assertEqual(br.q.qsize(),1)
        class Download:
            suggested_filename='掌柜导出.xlsx'
            def save_as(_,path):path.write_bytes(self.file.read_bytes())
        br.download('mj',Download())
        row=self.w.state()['files'][0]
        self.assertEqual(row['k'],'mj')
        self.assertEqual((self.root/'exports'/row['name']).read_bytes(),self.file.read_bytes())
    def test_maij_ids(self):
        import maij
        self.assertEqual(maij.ids_of(['001','１','001']),['001','1'])
        self.assertEqual(len(maij.ids_of(list(map(str,range(10000))))),10000)
        for v in [[], [''], ['100.1'],['1e16'],[100],list(map(str,range(10001)))]:
            with self.assertRaises(ValueError):maij.ids_of(v)
        self.assertTrue(maij.selected(['已选择 2 个商品'],['1','2']))
        self.assertFalse(maij.selected(['最多 20000 个'],['1']))
        self.assertTrue(maij.selected(['指定商品2个'],['1','2']))
        self.assertFalse(maij.selected(['指定商品3个'],['1','2']))
        self.assertTrue(maij.trusted(maij.URL))
        self.assertFalse(maij.trusted('https://example.com/item/export'))
        self.assertFalse(maij.trusted('https://tb.maijsoft.cn/item/delete'))
        self.w.action(dict(action='maij',ids=['001','001','2']))
        self.assertEqual(self.w.state()['mj']['count'],2)
        with self.assertRaises(ValueError):self.w.action(dict(action='maij',ids=['3']))
        self.assertFalse(self.w.browser.q.get()[1][2])
    def test_maij_file(self):
        import maij
        path=self.root/'demo.csv'
        path.write_text('商品 ID,商家编码,SKU ID\n001,A,003\n001,B,004\n2,C,005\n',encoding='utf-8-sig')
        self.assertEqual(maij.check_file(path,['001','2']),3)
        for ids in [['001'],['001','2','3']]:
            with self.assertRaises(ValueError):maij.check_file(path,ids)
        with self.assertRaises(ValueError):maij.check_file(self.file,['1'])
        path.write_text('商品ID,商家编码,SKUID\n001,X,1.4E+12\n')
        with self.assertRaises(ValueError):maij.check_file(path,['001'])
        book=openpyxl.Workbook()
        book.active.append(['商品ID','SKU ID','商家编码'])
        book.active.append(['002','00004','abc']);book.save(self.file);book.close()
        self.assertEqual(maij.check_file(self.file,['002']),1)
        b=self.w.browser
        b.mj={'token':'x'};b.watching=('x',['002'])
        class Download:
            suggested_filename='demo.xlsx'
            def save_as(_,path):path.write_bytes(self.file.read_bytes())
        b.download('mj',Download())
        self.assertEqual(b.mj['file'],self.w.state()['files'][0]['id'])
        self.assertEqual(b.mj['rows'],1)
    def test_maij_no_unverified_submit(self):
        import maij
        from unittest.mock import Mock
        page=Mock()
        with patch.object(maij,'fill',return_value=False):
            with self.assertRaises(ValueError):maij.run(page,['2'],True,print,lambda:False)
            maij.run(page,['2'],False,lambda s:None,lambda:False)
            page.get_by_text.assert_not_called()
        with patch.object(maij,'fill',return_value=True),patch.object(maij,'fields'),patch.object(maij,'records',return_value={}),patch.object(maij,'txt') as button:
            with self.assertRaises(ValueError):maij.run(page,['2'],True,lambda s:None,lambda:True)
            button.return_value.click.assert_not_called()
            flags=iter([False,True])
            maij.run(page,['2'],True,lambda s:None,lambda:next(flags))
            button.return_value.click.assert_called_once()
    def bind(self):
        self.event('绑定 '+self.bot.pin)
        self.bot.bind(self.bot.candidate['token'])
        self.w.action(dict(action='enable',grp='grp',staff='u1',enabled=True))
    def upload(self,index):
        payload=dict(action='review',id='r'+str(index)*32,n=1,name='测试.xlsx',grp='grp',staff='u1',data=base64.b64encode(self.file.read_bytes()).decode())
        with patch.object(app,'spawn',lambda f,*a:f(*a)):self.w.action(payload)
        return self.w.state()['jobs'][0]
    def test_delivery_and_decisions(self):
        calls=[]
        def request(url,**kw):
            calls.append((url,kw))
            if 'oauth2' in url:return {'accessToken':'fake'}
            if 'media/upload' in url:
                self.assertEqual(kw['files']['media'][1].read(),self.file.read_bytes())
                return dict(media_id='media',errcode=0)
            if 'sendBySession' in url:return {'errcode':0}
            return dict(processQueryKey='ok')
        self.bot.request=request
        with self.assertRaises(ValueError):self.upload(0)
        self.bind()
        j=self.upload(1);self.assertEqual(j['stage'],'待复核')
        self.assertEqual(calls[-1][1]['json']['at']['atUserIds'],['u1'])
        self.assertEqual(calls[-2][1]['json']['msgKey'],'sampleFile')
        self.assertEqual(json.loads(calls[-2][1]['json']['msgParam'])['fileName'],'测试.xlsx')
        n=len(calls);self.upload(1);self.assertEqual(len(calls),n)
        b=j['batch']
        for override in (dict(conversationId='other'),dict(senderStaffId='other'),dict(robotCode='other'),dict(isInAtList=False),dict(conversationType='1')):
            self.assertFalse(self.event('通过 '+b,**override))
        for text in ['通过','通过 ABC','不通过 '+b,'通过 '+b+' 吗','通过 '+b+' 驳回']:
            self.assertFalse(self.event(text))
        self.assertTrue(self.event('通过 '+b,msgId='first'))
        self.assertFalse(self.event('驳回 '+b+' 价格'))
        self.assertEqual(self.w.state()['jobs'][0]['stage'],'已复核')
        self.bot.session={}
        j=self.upload(2);self.assertIn('单聊',j['notice'])
        self.assertFalse(self.event('通过 '+j['batch'],msgId='first'))
        self.assertTrue(self.event('驳回 '+j['batch']+' 核对价格'))
        self.assertEqual(self.w.state()['jobs'][0]['reason'],'核对价格')
    def test_fail_closed(self):
        self.bind()
        def request(*args,**kw):raise RuntimeError('offline')
        self.bot.request=request
        j=self.upload(3)
        self.assertIn('失败',j['stage'])
        self.assertFalse(self.event('通过 '+j['batch']))

class ExportRecords(unittest.TestCase):
    head=['#','记录 ID','导出时间↓','操作人','导出范围','导出内容','','状态','商品数量','失败','操作']
    def row(self,rid,owner='甲',n=2,cols='商品ID/SKU ID/商家编码',status='运行中',fail='0',qty=None):
        done=status=='已完成'
        if qty is None:qty=str(n) if done else '0'
        return ['1',str(rid),'2026-12-23\n13:20:19',owner,f'指定商品{n}个',cols,'再次选中',
                status,qty,fail,'下载Excel' if done else '停止运行']
    def parse(self,*rows):
        import maij
        return maij.parse_records([self.head,*rows])
    def test_shared_store_same_second(self):
        import maij
        old=self.parse(self.row(10),self.row(9))
        same=self.parse(self.row(14,n=497,cols='商品ID/1:1主图1/货号/价格/商家编码'),
                        self.row(13,n=2,cols='商品ID/商家编码/SKU数量'),
                        self.row(12,n=7),self.row(11),self.row(10))
        self.assertEqual(maij.choose(old,same,2,'',None).rid,'11')
        self.assertIsNone(maij.choose(old,same,2,'其他',None))
        self.assertIsNone(maij.choose(old,old,2,'',None))
        more=self.parse(self.row(15,'乙'),self.row(11),self.row(10))
        with self.assertRaises(ValueError):maij.choose(old,more,2,'',None)
        locked=maij.choose(old,more,2,'甲',None)
        self.assertEqual(locked.rid,'11')
        self.assertIsNone(maij.choose(old,self.parse(self.row(16),self.row(10)),2,'甲',locked))
        with self.assertRaises(ValueError):maij.choose(old,self.parse(self.row(11,'乙')),2,'甲',locked)
    def test_schema(self):
        import maij
        with self.assertRaises(ValueError):self.parse()
        self.assertEqual(self.parse(['暂无数据']),{})
        with self.assertRaises(ValueError):self.parse(self.row(1),self.row(1))
        with self.assertRaises(ValueError):self.parse(self.row(1),self.row(2))
        with self.assertRaises(ValueError):maij.parse_records([self.head[:-1],self.row(1)])
        r=self.row(2,n='1,025',status='已完成')
        r.pop(6)
        item=self.parse(r)['2']
        self.assertTrue(maij.matches(item,1025,'甲'))
        self.assertTrue(maij.ready(item,1025))
    def test_complete_only(self):
        import maij
        self.assertFalse(maij.ready(self.parse(self.row(1))['1'],2))
        for change in [dict(fail='1'),dict(qty='1'),dict(fail='-'),dict(status='已停止')]:
            r=self.row(1,**{'status':'已完成',**change})
            with self.assertRaises(ValueError):maij.ready(self.parse(r)['1'],2)
        for action,expected in [('下载Excel',True),('下载 Excel',True),('停止运行',False),
                                ('再次选中',False),('下载Excel / 删除',False)]:
            r=self.row(1,status='已完成')
            r[-1]=action
            self.assertEqual(maij.ready(self.parse(r)['1'],2),expected)
    def simulate(self,history,should_download):
        import maij
        from unittest.mock import Mock
        page=Mock(url=maij.URL)
        page.get_by_text.return_value.count.return_value=1
        note=[];tracked=[]
        with patch.object(maij,'fill',return_value=True),patch.object(maij,'fields'), \
          patch.object(maij,'records',side_effect=history),patch.object(maij,'txt') as start, \
          patch.object(maij,'progress_popup',return_value=False), patch.object(maij,'confirm_export') as confirm, patch.object(maij,'click_download') as down:
            maij.run(page,['01','02'],True,note.append,lambda:down.called,'甲',tracked.append)
            start.return_value.click.assert_called_once()
            confirm.assert_called_once()
            if should_download:
                down.assert_called_once_with(page,'11')
                self.assertEqual(tracked,['11'])
            else:
                down.assert_not_called()
                self.assertIn('勿重复提交',note[-1])
        return note
    def test_reordered_rows(self):
        old=self.row(10,status='已完成')
        new=self.row(11,status='已完成')
        notes=self.simulate([self.parse(old),self.parse(self.row(11),old),
             self.parse(self.row(12,'乙',status='已完成'),new,old)],True)
        self.assertTrue(any('运行中' in note for note in notes))
        self.simulate([{},self.parse(new),self.parse(new)],True)
    def test_timeout_never_reassigns(self):
        self.simulate([self.parse(self.row(10)),self.parse(self.row(11))]+
            [self.parse(self.row(12,status='已完成'))]*59,False)
    def test_progress_close_only(self):
        import maij
        from unittest.mock import Mock
        page=Mock(url=maij.URL)
        page.frames=[page]
        close=Mock();close.is_visible.return_value=True;close.is_enabled.return_value=True
        page.get_by_text.return_value.all.return_value=[close]
        panel=close.locator.return_value;panel.count.return_value=1
        panel.inner_text.return_value='已完成，共有7个商品，成功导出7个，导出成功'
        self.assertEqual(maij.progress_popup(page,7,lambda x:None),'closed')
        close.click.assert_called_once()
        panel.wait_for.assert_called_once_with(state='hidden',timeout=10000)
        close.reset_mock()
        panel.inner_text.return_value='正在导出 50%'
        self.assertIs(maij.progress_popup(page,7,lambda x:None),True)
        close.click.assert_not_called()
        panel.inner_text.return_value='已完成，共有7个商品，成功导出6个，100% 导出成功'
        with self.assertRaises(ValueError):maij.progress_popup(page,7,lambda x:None)
        close.click.assert_not_called()
    def test_operator_validation(self):
        import maij
        from browser_tasks import Browser
        from unittest.mock import Mock
        import threading
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        browser=Browser(Mock(lock=threading.RLock(),root=Path(tmp.name)))
        with self.assertRaises(ValueError):browser.batch(['1'],True,'甲\n乙')
        browser.batch(['1'],True,' 甲 ')
        self.assertEqual(browser.q.get_nowait()[1][-2:],('甲','sku'))
        browser.track('100')
        self.assertEqual(browser.mj['recordId'],'100')
        restarted=Browser(Mock(lock=threading.RLock(),root=Path(tmp.name)))
        restarted.resume()
        self.assertEqual(restarted.q.get_nowait()[1][0],'resume')
        self.assertEqual(restarted.mj['recordId'],'100')


class ExcelExport(unittest.TestCase):
    header=['商品ID','活动价','库存','发货时间','让利比例','补贴金额']
    guide=['必填',99,'商品参加本次活动的库存数量。\n单位：个\n输入示例：100','非必选','请填写超级立减让利比例，输入示例：10','金额']
    def sample(self):
        book=openpyxl.Workbook()
        book.active.title='说明';book.active['A1']='原始说明'
        ws=book.create_sheet('商品导入列表')
        ws.append(['基础信息','商品优惠设定',None,None,'必填'])
        ws.merge_cells('B1:D1')
        ws.append(self.header);ws.append(self.guide)
        ws.row_dimensions[3].height=200
        ws['C3'].fill=openpyxl.styles.PatternFill('solid',fgColor='BBFFCC')
        ws['A4']='旧样例';ws['B4']=123;ws['F4']=56
        ws['B4'].number_format='0.00'
        ws['A6']='待清除';ws['B6']=444
        raw=io.BytesIO();book.save(raw);book.close()
        return raw.getvalue()
    def spec(self):
        return dict(sheet='商品导入列表',header=self.header,prefix=[self.header,self.guide],
            columns=[0,1,5],ids=[0],rows=[['000012345678901234',99,39.1],['2',79,29.1]])
    def test_guide_row_and_styles(self):
        from excel_export import render
        progress=[]
        result=render(self.spec(),self.sample(),lambda p,m:progress.append(p))
        book=openpyxl.load_workbook(io.BytesIO(result));ws=book['商品导入列表']
        self.assertEqual(book['说明']['A1'].value,'原始说明')
        self.assertIn('B1:D1',str(ws.merged_cells.ranges))
        self.assertEqual([c.value for c in ws[2]],self.header)
        self.assertEqual([c.value for c in ws[3]],self.guide)
        self.assertEqual(ws.row_dimensions[3].height,200)
        self.assertEqual(ws['C3'].fill.fgColor.rgb[-6:],'BBFFCC')
        self.assertEqual(ws['A4'].value,'000012345678901234')
        self.assertEqual(ws['F4'].value,39.1)
        self.assertEqual(ws['B5'].number_format,'0.00')
        self.assertEqual(ws['A5'].value,'2')
        self.assertIsNone(ws['A6'].value)
        self.assertEqual(progress,sorted(progress))
        book.close()
    def test_template_mismatch(self):
        from excel_export import render
        spec=self.spec();spec['header']=['其他列']
        with self.assertRaises(ValueError):render(spec,self.sample(),lambda *x:None)
    def test_price_guard53(self):
        from excel_export import render
        spec=self.spec();spec['rule']='yk-hy'
        render(spec,b'',lambda *x:None)
        spec['rows'][0][2]=100
        with self.assertRaises(ValueError):render(spec,b'',lambda *x:None)
    def test_plain_output(self):
        from excel_export import render
        spec=self.spec();spec['rows'][0][0]='=123'
        result=render(spec,b'',lambda *x:None)
        book=openpyxl.load_workbook(io.BytesIO(result));ws=book.active
        self.assertEqual(ws['A3'].data_type,'s')
        self.assertEqual(ws['F4'].value,29.1)
        self.assertEqual(ws['C2'].value,self.guide[2])
        book.close()

if __name__=='__main__':unittest.main(verbosity=2)
