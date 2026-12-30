"""Local project files, background Blender jobs and non-destructive TI overlays."""
import ctypes
import gc
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
import zipfile
from datetime import datetime
from pathlib import Path, PureWindowsPath

BASE = Path(__file__).resolve().parent
VERSION = '0.1.0-alpha.1'
MOD = 'GensokyoOrbitStudio'
TITLE = 'Gensokyo Orbit · Studio'
TEMPLATE = 'TICouncilorAppearanceTemplate.json'
BUNDLE = 'go_studio'
MODELS = {'.pmx', '.pmd'}
DEFAULTS = dict(turn=100, nod=100, breath=100, blinks=2, smile=25, zoom=100, yaw=12, x=0, y=0)
BONES = {
    'head': ('头部 *','頭','head','头','頭部','J_Bip_C_Head','mixamorig:Head'),
    'neck': ('颈部','首','neck','颈','J_Bip_C_Neck','mixamorig:Neck'),
    'chest': ('上半身','上半身2','上半身２','上半身','Chest','UpperChest','Spine2','Spine','J_Bip_C_Chest'),
    'eyes': ('视线','両目','BothEyes','eyes','双眼'),
    'eye_l': ('左眼','左目','Eye_L','Eye.L','LeftEye','左眼','J_Adj_L_FaceEye'),
    'eye_r': ('右眼','右目','Eye_R','Eye.R','RightEye','右眼','J_Adj_R_FaceEye'),
    'arm_l': ('左上臂','左腕','Arm_L','UpperArm.L','LeftArm','左臂','J_Bip_L_UpperArm'),
    'arm_r': ('右上臂','右腕','Arm_R','UpperArm.R','RightArm','右臂','J_Bip_R_UpperArm'),
    'blink': ('眨眼','まばたき','まばたきＶ','まばたきV','まばたき１','まばたき1','瞬き','blink','眨眼'),
    'smile': ('微笑','にやり','口角上げ','にっこり','にこり','微笑み','smile','微笑'),
}
LEADERS = dict(Resist='抵抗派', Destroy='人类至上派', Escape='出走派', Cooperate='学院派',
               Submit='服从派', Appease='求安派', Exploit='主动派')


def read(file):
    return json.loads(Path(file).read_text(encoding='utf-8-sig'))


def write(file, data):
    file = Path(file)
    file.parent.mkdir(parents=True, exist_ok=True)
    temp = file.with_suffix('.tmp')
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    temp.replace(file)


def mapping(report):
    result = {}
    for key, (_, *aliases) in BONES.items():
        values = report['morphs' if key in ('smile','blink') else 'bones']
        lookup = {v.casefold():v for v in values if v}
        result[key] = next((lookup[a.casefold()] for a in aliases if a.casefold() in lookup), '')
    return result


def targets(game):
    """Resolve slots from the real local templates, with an offline catalog fallback."""
    original = game/'TerraInvicta_Data/StreamingAssets/Templates'/TEMPLATE
    enabled = game/'Mods/Enabled'
    lookup = read(BASE/'mod/characters.json')
    default = read(BASE/'mod/templates'/TEMPLATE)
    live = enabled/'GensokyoOrbit'/TEMPLATE
    portraits = {r['dataName']:lookup.get(r.get('portraitYoung','').split('portrait_')[-1],'')
                 for r in (read(live) if live.is_file() else default)}
    rows = read(original) if original.is_file() else default
    if original.is_file():
        for folder in sorted(enabled.glob('*')):
            p = folder/TEMPLATE
            if folder.name in (MOD,'GensokyoOrbit') or not p.is_file():
                continue
            try:
                rows.extend(r for r in read(p) if isinstance(r,dict) and 'dataName' in r)
            except (ValueError,OSError):
                continue
    result = {}
    for r in rows:
        key = r['dataName']
        if key.endswith('Leader01'):
            label=LEADERS.get(key[:-8],key)+'领袖'
        elif key.startswith('HydraImage'):
            label='海德拉'
        elif key.startswith('CharImage'):
            label='理事'
        else:
            label='扩展外观'
        result[key]='  ·  '.join(filter(None,[label,portraits.get(key),key]))
    return dict(sorted(result.items(),key=lambda it:('Leader01' not in it[0],it[0].rstrip('0123456789'),
                                                       int(re.search(r'\d+$',it[0])[0]) if re.search(r'\d+$',it[0]) else 0)))


def unpack(archive, dest):
    """Extract only model and texture data. Reject absolute paths, streams and traversal."""
    allow=MODELS | {'.png','.jpg','.jpeg','.bmp','.tga','.sph','.spa','.dds','.tif','.tiff','.gif','.tex','.webp'}
    models=[]
    with zipfile.ZipFile(archive,metadata_encoding='cp932') as z:
        if len(z.infolist())>15000 or sum(m.file_size for m in z.infolist()) > 3*1024**3:
            raise ValueError('压缩包过大，请解压后选择模型文件')
        for member in z.infolist():
            name=PureWindowsPath(member.filename)
            if member.is_dir() or name.suffix.lower() not in allow:
                continue
            if name.anchor or '..' in name.parts or any(':' in x or x.rstrip(' .')!=x or
                    re.match(r'^(CON|PRN|AUX|NUL|COM\d|LPT\d)(\.|$)',x,re.I) for x in name.parts):
                raise ValueError('压缩包中的路径不安全，请检查模型')
            if member.flag_bits & 1:
                raise ValueError('压缩包已加密，请先自行解压再选择模型')
            dst=dest.joinpath(*name.parts)
            if not dst.resolve().is_relative_to(dest.resolve()):
                raise ValueError('文件路径超出导入目录')
            dst.parent.mkdir(parents=True,exist_ok=True)
            with z.open(member) as src, dst.open('xb') as f:
                shutil.copyfileobj(src,f)
            if name.suffix.lower() in MODELS:
                models.append(dst)
    if not models:
        raise ValueError('未找到 PMX / PMD。嵌套压缩包请先展开')
    return sorted(models)


def fingerprint(entry):
    data=[VERSION,entry['path'],entry['settings'],entry['mapping'],entry['uid'],entry.get('revision','')]
    return hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()[:24]


def new_entry(path, sandbox=''):
    return dict(uid=uuid.uuid4().hex[:12], path=str(path), sandbox=str(sandbox),
                name=path.stem, settings=DEFAULTS.copy(), mapping={}, slots=[], report={})


def run_blender(cfg, entry, mode, dest):
    path=Path(entry['path'])
    if not path.is_file():
        raise FileNotFoundError(f'模型已移动，请重新导入 {path.name}')
    exe=Path(cfg['blender'])
    if not exe.is_file() or exe.name.lower()!='blender.exe':
        raise ValueError('请在环境设置中选择 blender.exe')
    if mode!='scan' and not entry['mapping'].get('head'):
        raise ValueError(entry['name']+' 缺少头部映射')
    if mode=='render' and not Path(cfg['ffmpeg']).is_file():
        raise ValueError('请在环境设置中指定可用的 FFmpeg')
    job=dest/'job.json'
    write(job,dict(path=str(path),mode=mode,mapping=entry['mapping'],settings=entry['settings'],
                   sandbox=entry.get('sandbox',''),ffmpeg=cfg['ffmpeg']))
    res=dest/'result.json'
    res.unlink(missing_ok=True)
    args=[str(exe),'-b','--offline-mode','--disable-autoexec','-t','5','--python-exit-code','1',
          '--python',str(BASE/'engine/worker.py'),'--',str(job)]
    with (dest/'blender.log').open('wb') as log:
        # A frozen Qt app adds its own DLL directory. Do not pass it to Blender.
        if getattr(sys,'frozen',False):
            ctypes.windll.kernel32.SetDllDirectoryW(None)
        try:
            proc=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW)
        finally:
            if getattr(sys,'frozen',False):
                ctypes.windll.kernel32.SetDllDirectoryW(sys._MEIPASS)
        try:
            proc.wait(timeout=600)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
            raise RuntimeError('Blender 超时，请检查模型及日志')
    if proc.returncode or not res.is_file():
        raise RuntimeError('Blender 未完成，请检查 '+str(dest/'blender.log'))
    result=read(res)
    if 'error' in result:
        raise ValueError(result['error'])
    return result


def scan(cfg, entry, home):
    report=run_blender(cfg,entry,'scan',home/'checks'/entry['uid'])
    old=entry.get('mapping',{})
    guess=mapping(report)
    for key,value in old.items():
        if not value or value in report['morphs' if key in ('smile','blink') else 'bones']:
            guess[key]=value
    entry.update(report=report,mapping=guess,revision=uuid.uuid4().hex[:10],error='')
    return entry


def make_icon(src, dst, info):
    from PySide6.QtGui import QImage, QPainter, QPainterPath, QLinearGradient, QPen, QColor
    from PySide6.QtCore import Qt, QRectF
    person=QImage(str(src))
    if person.isNull():
        raise ValueError('无法读取渲染立绘')
    img=QImage(256,256,QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    pen=QPainter(img)
    pen.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
    poly=QPainterPath()
    poly.moveTo(16,128)
    for x,y in [(72,31),(184,31),(240,128),(184,225),(72,225)]:
        poly.lineTo(x,y)
    poly.closeSubpath()
    gradient=QLinearGradient(0,0,0,230)
    gradient.setColorAt(0,QColor('#829bbf'))
    gradient.setColorAt(1,QColor('#172339'))
    pen.fillPath(poly,gradient)
    pen.setClipPath(poly)
    side=37/max(.058,min(.17,info['gap']))
    pen.drawImage(QRectF(128-side*info['x'],134-side*info['y'],side,side),person)
    pen.setClipping(False)
    pen.strokePath(poly,QPen(QColor('#091627'),8))
    pen.strokePath(poly,QPen(QColor('#b9e9ee'),3))
    pen.end()
    if not img.save(str(dst)):
        raise OSError('无法写入图标')


def validate(entries, available):
    active=[e for e in entries if e['slots']]
    if not active:
        raise ValueError('请先在「替换角色」中分配至少一个外观')
    seen=set()
    for e in active:
        if e.get('error') or not e['mapping'].get('head'):
            raise ValueError(f"{e['name']} 尚未通过检查或缺少头部映射")
        for slot in e['slots']:
            if slot not in available:
                raise ValueError('当前游戏中找不到目标 '+slot)
            if slot in seen:
                raise ValueError('多个模型选中了同一外观 '+slot)
            seen.add(slot)
    return active


def deploy(source,game):
    mods=game/'Mods'
    enabled=mods/'Enabled'
    target=enabled/MOD
    if not (game/'TerraInvicta.exe').is_file():
        raise ValueError('请选择包含 TerraInvicta.exe 的游戏目录')
    backups=mods/'GensokyoOrbitStudioBackups'
    for p in (mods,enabled,target,backups):
        if p.is_symlink() or p.is_junction():
            raise ValueError('安装路径包含链接，请检查目录 '+str(p))
    if (mods/'Disabled'/MOD).exists():
        raise ValueError('已停用的同名覆盖包仍在 Disabled 中，请先启用或移出该目录')
    token=datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]
    enabled.mkdir(parents=True,exist_ok=True)
    backups.mkdir(exist_ok=True)
    staging=backups/('pending-'+token)
    prior=backups/token
    if target.exists():
        marker=target/'ModInfo.json'
        if not marker.is_file() or read(marker).get('Title')!=TITLE:
            raise ValueError('目标目录不属于本工具，已停止安装')
    shutil.copytree(source,staging)
    for p in source.iterdir():
        with p.open('rb') as src,(staging/p.name).open('rb') as dst:
            if hashlib.file_digest(src,'sha256').digest()!=hashlib.file_digest(dst,'sha256').digest():
                raise OSError('复制校验失败，未更改启用的 Mod')
    if target.exists():
        target.rename(prior)
    try:
        staging.rename(target)
    except OSError:
        if prior.exists() and not target.exists():
            prior.rename(target)
        raise
    return target


def build_project(cfg, entries, home, install, status):
    import bundles
    game=Path(cfg['game'])
    if not (game/'TerraInvicta_Data/StreamingAssets/AssetBundles/charactericons').is_file():
        raise ValueError('找不到游戏资源包，请选择正确的游戏根目录')
    active=validate(entries,targets(game))
    folder=home/'builds'/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:5])
    src,mod=folder/'input',folder/MOD
    src.mkdir(parents=True)
    rows=[]
    for idx,e in enumerate(active,1):
        status(f'渲染 {idx}/{len(active)}   {e["name"]}')
        dest=home/'render'/fingerprint(e)
        if not all((dest/x).is_file() for x in ('idle.mp4','portrait.png','result.json')) or 'error' in read(dest/'result.json'):
            info=run_blender(cfg,e,'render',dest)
        else:
            info=read(dest/'result.json')
        key='go_'+e['uid']
        shutil.copyfile(dest/'portrait.png',src/(key+'.png'))
        shutil.copyfile(dest/'idle.mp4',src/(key+'.mp4'))
        make_icon(dest/'portrait.png',src/(key+'_icon.png'),info)
        for slot in e['slots']:
            row={'dataName':slot}
            for age in ('Young','Old'):
                row['portrait'+age]=BUNDLE+'/'+key
                row['icon'+age]=BUNDLE+'/'+key+'_icon'
                row['idleVideo'+age]=BUNDLE+'_video/'+key
            rows.append(row)
    for video in (False,True):
        status('构建并回读视频资源包' if video else '构建并回读立绘和图标')
        file,files=bundles.build(src,mod,video,game)
        gc.collect()
        bundles.verify(file,files)
        gc.collect()
    write(mod/TEMPLATE,rows)
    write(mod/'ModInfo.json',dict(Title=TITLE,Author='Orbit Studio',ModURL='',
          Description='自定义理事外观，关闭后恢复原有 Mod 或游戏外观。',LoadOrder=210))
    status('校验交付压缩包')
    archive=folder/(MOD+'.zip')
    with zipfile.ZipFile(archive,'w') as z:
        for f in mod.iterdir():
            z.write(f,MOD+'/'+f.name)
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:
            raise OSError('导出文件校验失败')
    if install:
        status('备份旧覆盖包并安装')
        deploy(mod,game)
    return str(archive)
