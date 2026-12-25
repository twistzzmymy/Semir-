from pathlib import Path
import urllib.request
import sys
root=Path(__file__).resolve().parent
failed=False
for asset in ['xlsx@0.18.5/dist/xlsx.full.min.js','jszip@3.10.1/dist/jszip.min.js','echarts@5.4.3/dist/echarts.min.js']:
    path=root/asset.split('/')[-1]
    if path.exists() and path.stat().st_size>50000:continue
    for cdn in ['https://cdn.jsdelivr.net/npm/','https://fastly.jsdelivr.net/npm/']:
        try:
            with urllib.request.urlopen(cdn+asset,timeout=30) as r:body=r.read()
            if len(body)<50000 or body.strip().startswith(b'<'):continue
            path.write_bytes(body)
            break
        except OSError:pass
    else:print('无法下载 '+asset+'，请检查网络后重新运行安装。');failed=True
sys.exit(int(failed))
