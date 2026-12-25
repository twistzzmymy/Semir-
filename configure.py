import getpass,json,re,os,sys
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
import keyring
SERVICE='ActivityWorkbench.Local.V3'
def read():
    val=keyring.get_password(SERVICE,'ding')
    return json.loads(val) if val else {}
def main():
    print('配置钉钉企业应用机器人。密钥只写入当前 Windows 用户的凭据管理器。')
    old=read()
    def ask(label,k,secret=False):
        prompt=label+('（回车保留原值）' if old.get(k) else '')+' > '
        return (getpass.getpass(prompt) if secret else input(prompt)).strip() or old.get(k,'')
    key=ask('Client ID / AppKey','key')
    secret=ask('Client Secret / AppSecret','secret',True)
    robot=ask('RobotCode（通常与 Client ID 相同）','robot') or key
    if not key or not secret:raise SystemExit('缺少应用凭据')
    data=dict(key=key,secret=secret,robot=robot)
    if input('是否配置同群的固定 Webhook 作为会话到期后的 @ 备用通道？仅已配置该通道才选 y [y/N] ').lower()=='y':
        data['hookgroup']=ask('核对目标群 openConversationId（可从绑定页复制）','hookgroup')
        url=ask('同群自定义机器人的 Webhook','hook',True)
        if not re.fullmatch(r'https://oapi\.dingtalk\.com/robot/send\?access_token=[a-zA-Z0-9_-]+',url) or not data['hookgroup']:raise SystemExit('请检查群 ID 或 Webhook 地址')
        data.update(hook=url,sign=ask('加签密钥（无需加签可留空）','sign',True))
    keyring.set_password(SERVICE,'ding',json.dumps(data))
    print('凭据保存完成，请重启工作台服务。')
if __name__=='__main__':main()
