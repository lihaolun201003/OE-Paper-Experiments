"""Freeze published geometry-to-device tables for independent cost checks in SYS-08/09."""
from sources import *
import zipfile
folder=a/'Library'
paths={'devices.csv.gz':source['deviceLib'],'recipes.csv.gz':source['recipes'],'planar.csv':sp/'01_geometry_extraction/planar_domains.csv'}
items={tag:dict(original=ref(p),sha256=sha(p))for tag,p in paths.items()}
with zipfile.ZipFile(folder/'devices.zip','x',zipfile.ZIP_DEFLATED)as z:
 for tag,p in paths.items():z.write(p,tag)
with (folder/'devices.json').open('x',encoding='utf8')as f:
 json.dump(dict(inputs=items,archive=sha(folder/'devices.zip'),script=sha(P(__file__)),command=[sys.executable,'-B',*sys.argv],cwd=str(root)),f,indent=2,ensure_ascii=False)
