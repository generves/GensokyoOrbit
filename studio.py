"""幻想乡轨道 · local Windows portrait studio."""
import sys
import shutil
import uuid
import random
import traceback
from copy import deepcopy
from pathlib import Path

from PySide6.QtCore import Qt, Signal, QThread, QTimer, QUrl, QDir, QRectF, QSignalBlocker, QSize
from PySide6.QtGui import (QColor, QDesktopServices, QIcon, QPainter, QPen, QPixmap,
                            QRadialGradient, QFont, QFontMetrics)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QLabel, QVBoxLayout, QHBoxLayout, QFormLayout,
    QListWidget, QListWidgetItem, QTabWidget, QSlider, QPushButton, QLineEdit, QComboBox,
    QFileDialog, QMessageBox, QDialog, QDialogButtonBox, QScrollArea, QProgressBar,
    QAbstractItemView, QSizePolicy, QCheckBox,
)
from project import (BASE, VERSION, BONES, DEFAULTS, MODELS, MOD, read, write, targets, mapping,
                     new_entry, unpack, scan, fingerprint, run_blender, build_project, validate)

ALIGN=Qt.AlignmentFlag
QDir.addSearchPath('orbit',str(BASE/'assets'))
ROOT=Path(sys.executable).parent if getattr(sys,'frozen',False) else BASE


def button(text, fn, style=''):
    b=QPushButton(text)
    b.setObjectName(style)
    b.setCursor(Qt.PointingHandCursor)
    b.clicked.connect(lambda checked=False:fn())
    return b


def label(text='', name=''):
    v=QLabel(text)
    v.setTextFormat(Qt.PlainText)
    v.setObjectName(name)
    return v


def row(*widgets):
    box=QHBoxLayout()
    box.setSpacing(8)
    for w in widgets:
        if w is None:
            box.addStretch()
        else:
            box.addWidget(w)
    return box


def panel(name='panel',pad=14):
    widget=QFrame()
    widget.setObjectName(name)
    box=QVBoxLayout(widget)
    box.setContentsMargins(pad,pad,pad,pad)
    box.setSpacing(10)
    return widget,box


def folder(path):
    path.mkdir(exist_ok=True,parents=True)
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


class Task(QThread):
    progress=Signal(str)

    def __init__(self,fn):
        super().__init__()
        self.fn=fn
        self.error=None

    def run(self):
        try:
            self.value=self.fn(self.progress.emit)
        except Exception as e:
            self.error=str(e) or type(e).__name__
            self.details=traceback.format_exc()


class Canvas(QWidget):
    def __init__(self):
        super().__init__()
        self.frames=[]
        self.sample=QPixmap(str(BASE/'assets/sample.png'))
        self.pos=0
        self.note='示例  /  博丽灵梦'
        self.setMinimumSize(268,210)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Expanding)

    def paintEvent(self,event):
        p=QPainter(self)
        p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        w,h=self.width(),self.height()
        size=min(w-16,h-18)
        x,y=(w-size)/2,(h-size)/2
        cx,cy=w/2,h/2
        g=QRadialGradient(cx,cy,size*.78)
        g.setColorAt(0,QColor('#324d63'))
        g.setColorAt(.72,QColor('#18283f'))
        g.setColorAt(1,QColor('#101b2c'))
        p.fillRect(self.rect(),g)
        rng=random.Random(424)
        for i in range(160):
            p.setPen(QPen(QColor(205,229,255,rng.randrange(48,180)),rng.choice([1,1,2])))
            p.drawPoint(rng.randrange(w),rng.randrange(h))
        p.setPen(QPen(QColor(157,220,239,62),1))
        for d in (.70,.76,.89):
            p.drawEllipse(QRectF(cx-size*d/2,cy-size*d/2,size*d,size*d))
        p.save()
        p.translate(cx,cy)
        for n in range(120):
            p.rotate(3)
            p.drawLine(0,-int(size*.38),0,-int(size*(.414 if n%10==0 else .392)))
        p.rotate(-24)
        p.drawEllipse(QRectF(-size*.7,-size*.21,size*1.4,size*.42))
        p.restore()
        if self.frames or self.note.startswith('示例'):
            img=self.frames[self.pos] if self.frames else self.sample
            p.drawPixmap(QRectF(x,y,size,size),img,QRectF(img.rect()))
        else:
            p.setPen(QColor('#c7d8ed'))
            p.drawText(self.rect(),ALIGN.AlignCenter,'调整参数后，点击生成预览')
        p.setPen(QColor('#84d8d8'))
        for sx,sy,dx,dy in [(x,y,1,1),(x+size,y,-1,1),(x,y+size,1,-1),(x+size,y+size,-1,-1)]:
            p.drawLine(int(sx),int(sy),int(sx+dx*14),int(sy))
            p.drawLine(int(sx),int(sy),int(sx),int(sy+dy*14))
        p.fillRect(14,14,p.fontMetrics().horizontalAdvance(self.note)+18,26,QColor(8,16,28,208))
        p.drawText(23,32,self.note)
        p.end()


class Window(QMainWindow):
    def __init__(self,home):
        super().__init__()
        self.home=Path(home)
        self.home.mkdir(exist_ok=True,parents=True)
        self.file=self.home/'project.json'
        self.setWindowTitle('幻想乡轨道  ·  角色工坊')
        self.setWindowIcon(QIcon(str(BASE/'assets/orbit.ico')))
        self.setAcceptDrops(True)
        self.resize(1290,810)
        area=QApplication.primaryScreen().availableGeometry()
        self.resize(min(self.width(),area.width()-26),min(self.height(),area.height()-50))
        self.loading=False
        self.task=None
        self.timer=QTimer(self)
        self.timer.setInterval(83)
        self.timer.timeout.connect(self.advance)
        self.data=read(self.file) if self.file.is_file() else dict(entries=[])
        self.data.setdefault('game',self.find_game())
        self.data.setdefault('blender',self.find_blender())
        self.data['ffmpeg']=self.data.get('external_ffmpeg') or str(next(
            (BASE/'engine/vendor/imageio_ffmpeg/binaries').glob('ffmpeg*.exe'),Path(shutil.which('ffmpeg') or 'ffmpeg.exe')))
        self.entries=self.data['entries']
        central,root=panel('root',16)
        self.setCentralWidget(central)
        header=QHBoxLayout()
        logo=label()
        logo.setPixmap(QPixmap(str(BASE/'assets/orbit.ico')).scaled(46,46,Qt.KeepAspectRatio,Qt.SmoothTransformation))
        header.addWidget(logo)
        title=QVBoxLayout()
        title.setSpacing(0)
        title.addWidget(label('幻想乡轨道  /  角色工坊','title'))
        title.addWidget(label('GENSOKYO ORBIT     •     TERRA INVICTA','eyebrow'))
        header.addLayout(title)
        header.addStretch()
        header.addWidget(label('开发预览   '+VERSION,'tag'))
        header.addSpacing(8)
        header.addWidget(button('打开工作区',lambda:folder(self.home)))
        header.addWidget(button('环境设置',self.settings))
        root.addLayout(header)
        content=QHBoxLayout()
        content.setSpacing(12)
        root.addLayout(content,1)
        left,layout=panel()
        left.setMinimumWidth(225)
        left.setMaximumWidth(310)
        content.addWidget(left,25)
        self.total=label('','tag')
        layout.addLayout(row(label('模型库','heading'),None,self.total))
        layout.addLayout(row(button('＋  批量导入',self.choose,'main'),button('文件夹',self.choose_dir)))
        self.library=QListWidget()
        self.library.setWordWrap(False)
        self.library.setTextElideMode(Qt.ElideMiddle)
        self.library.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.library.currentRowChanged.connect(self.select)
        layout.addWidget(self.library,1)
        self.dropinfo=label('拖入 PMX、PMD 或 ZIP\n文件夹将递归扫描模型','muted')
        self.dropinfo.setAlignment(ALIGN.AlignCenter)
        layout.addWidget(self.dropinfo)
        self.rescan=button('重新检查',self.recheck)
        self.remove=button('移出列表',self.forget)
        layout.addLayout(row(self.rescan,self.remove))
        center,middle=panel()
        content.addWidget(center,43)
        self.caption=label('动作预览','heading')
        self.caption.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.clock=label('0.00 / 6.00 s','time')
        head=row(self.caption,self.clock)
        head.setStretch(0,1)
        middle.addLayout(head)
        self.canvas=Canvas()
        middle.addWidget(self.canvas,1)
        self.seek=QSlider(Qt.Horizontal)
        self.seek.setRange(0,71)
        self.seek.valueChanged.connect(self.scrub)
        self.seek.sliderPressed.connect(self.pause)
        self.play=button('播放',self.toggle)
        self.play.setFixedWidth(72)
        middle.addLayout(row(self.play,self.seek))
        self.preview=button('生成动作预览',self.start_preview,'primary')
        self.preview.setMinimumHeight(40)
        middle.addWidget(self.preview)
        self.tabs=QTabWidget()
        self.tabs.setMinimumWidth(350)
        self.tabs.setMaximumWidth(485)
        content.addWidget(self.tabs,35)
        self.check_panel()
        self.motion_panel()
        self.targets_panel()
        self.status=label('','muted')
        self.status.setSizePolicy(QSizePolicy.Ignored,QSizePolicy.Preferred)
        self.progress=QProgressBar()
        self.progress.setRange(0,0)
        self.progress.setFixedSize(92,5)
        self.progress.hide()
        self.export=button('仅打包',lambda:self.start_build(False))
        self.install=button('打包并安装 Mod',lambda:self.start_build(True),'main')
        self.install.setMinimumHeight(42)
        self.count=label('','tag')
        foot=row(self.progress,self.status,self.count,self.export,self.install)
        foot.setStretch(1,1)
        root.addLayout(foot)
        self.load_targets()
        self.refresh(0)
        self.message('选择模型并分配外观，设置会自动保存。' if Path(self.data['blender']).is_file() else '请先在环境设置中选择 Blender 5.1。')

    def find_game(self):
        for drive in 'SCDEFGHIJKLMNOPQRTUVWXYZ':
            for part in ('steam','SteamLibrary','Program Files (x86)/Steam'):
                p=Path(drive+':/')/part/'steamapps/common/Terra Invicta'
                if (p/'TerraInvicta.exe').is_file():
                    return str(p)
        return ''

    def find_blender(self):
        for d in ('S:/blender','C:/Program Files/Blender Foundation/Blender 5.1'):
            p=Path(d)/'blender.exe'
            if p.is_file():
                return str(p)
        return shutil.which('blender') or ''

    def check_panel(self):
        pane,box=panel('tab')
        self.tabs.addTab(pane,'检查与映射')
        self.summary=label('','summary')
        self.summary.setWordWrap(True)
        box.addWidget(self.summary)
        self.details=button('查看检查报告',self.report)
        self.auto=button('自动匹配',self.remap)
        box.addLayout(row(self.details,self.auto))
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        inner=QWidget()
        form=QFormLayout(inner)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form.setContentsMargins(2,6,8,2)
        form.setVerticalSpacing(9)
        self.pickers={}
        for key, (name,*_) in BONES.items():
            pick=QComboBox()
            pick.setMaxVisibleItems(14)
            pick.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            pick.setMinimumContentsLength(9)
            pick.currentIndexChanged.connect(lambda _,k=key:self.set_bone(k))
            form.addRow(name,pick)
            self.pickers[key]=pick
        scroll.setWidget(inner)
        box.addWidget(scroll,1)
        box.addWidget(label('头部必选。其他项留空时跳过对应动作。','muted'))

    def motion_panel(self):
        pane,box=panel('tab')
        self.tabs.addTab(pane,'动作与镜头')
        self.sliders={}
        self.numbers={}
        for k,name,lo,hi in [('turn','转头',0,220),('nod','点头',0,220),('breath','呼吸',0,200),
                ('blinks','眨眼',0,5),('smile','微笑',0,100),('zoom','缩放',55,170),
                ('yaw','角度',-45,45),('x','水平',-30,30),('y','垂直',-30,30)]:
            if k in ('turn','zoom'):
                box.addWidget(label('待机动作  ·  6 秒循环' if k=='turn' else '镜头构图','heading'))
            self.sliders[k]=sl=QSlider(Qt.Horizontal)
            sl.setRange(lo,hi)
            sl.valueChanged.connect(lambda value,key=k:self.set_param(key,value))
            self.numbers[k]=num=label('','time')
            num.setFixedWidth(53)
            num.setAlignment(ALIGN.AlignRight|ALIGN.AlignVCenter)
            box.addLayout(row(label(name),sl,num))
        box.addStretch()
        self.reset=button('还原参数',self.reset_params)
        self.applyall=button('动作应用到全部',self.apply_params)
        box.addLayout(row(self.reset,self.applyall))

    def targets_panel(self):
        pane,box=panel('tab')
        self.tabs.addTab(pane,'替换角色')
        self.route=label('','summary')
        self.route.setWordWrap(True)
        box.addWidget(self.route)
        self.filter=QLineEdit()
        self.filter.setPlaceholderText('搜索角色、阵营或 CharImage 编号')
        self.filter.textChanged.connect(self.filter_targets)
        box.addWidget(self.filter)
        self.only=QCheckBox('仅显示当前模型已选的外观')
        self.only.toggled.connect(self.filter_targets)
        box.addWidget(self.only)
        self.slots=QListWidget()
        self.slots.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.slots.setTextElideMode(Qt.ElideMiddle)
        self.slots.setSelectionMode(QAbstractItemView.NoSelection)
        self.slots.itemChanged.connect(self.assign)
        box.addWidget(self.slots,1)
        note=label('可多选。已分配给其他模型的外观会锁定。切换模型后可继续分配。','muted')
        note.setWordWrap(True)
        box.addWidget(note)
        box.addWidget(button('清空当前模型的选择',self.clear_slots))

    def settings(self):
        d=QDialog(self)
        d.setWindowTitle('环境设置')
        d.resize(656,320)
        box=QVBoxLayout(d)
        box.addWidget(label('渲染与安装路径','heading'))
        edits={}
        def choose(k):
            if k=='game':
                s=QFileDialog.getExistingDirectory(d,'选择游戏根目录',edits[k].text())
            else:
                s=QFileDialog.getOpenFileName(d,'选择程序',edits[k].text(),'应用程序 (*.exe)')[0]
            if s:
                edits[k].setText(s)
        for k,title in [('blender','Blender 5.1'),('game','游戏目录'),('ffmpeg','FFmpeg')]:
            edits[k]=QLineEdit(self.data[k])
            lab=label(title)
            lab.setFixedWidth(94)
            box.addLayout(row(lab,edits[k],button('浏览',lambda key=k:choose(key))))
        helptext=label('需要在 Blender 5.1 中启用 MMD Tools。游戏目录应含 TerraInvicta.exe。工作区会保留模型路径、映射、渲染缓存和本地日志，请勿公开分享。','muted')
        helptext.setWordWrap(True)
        box.addWidget(helptext)
        ok=QDialogButtonBox()
        ok.addButton('保存',QDialogButtonBox.AcceptRole)
        ok.addButton('取消',QDialogButtonBox.RejectRole)
        ok.accepted.connect(d.accept)
        ok.rejected.connect(d.reject)
        box.addWidget(ok)
        if d.exec():
            old=self.data['ffmpeg']
            self.data.update({k:v.text().strip().strip('"') for k,v in edits.items()})
            if old!=self.data['ffmpeg']:
                self.data['external_ffmpeg']=self.data['ffmpeg']
            self.save()
            self.load_targets()
            self.refresh(self.library.currentRow())
            self.message('路径已保存。切换 Blender 后请重新检查模型。')

    def load_targets(self):
        try:
            self.catalog=targets(Path(self.data['game']))
        except Exception as e:
            self.catalog=targets(BASE/'mod')
            QMessageBox.warning(self,'读取外观列表失败',str(e))
        with QSignalBlocker(self.slots):
            self.slots.clear()
            for k,v in self.catalog.items():
                item=QListWidgetItem(v)
                item.setData(Qt.UserRole,k)
                item.setToolTip(v)
                item.setFlags(Qt.ItemIsEnabled|Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Unchecked)
                self.slots.addItem(item)

    def save(self):
        write(self.file,{k:v for k,v in self.data.items() if k!='ffmpeg'})

    def message(self,s):
        self.status.setToolTip(s)
        self.status.setText(QFontMetrics(self.status.font()).elidedText(s,Qt.ElideRight,max(310,self.status.width())))

    def current(self):
        i=self.library.currentRow()
        return self.entries[i] if 0<=i<len(self.entries) else None

    def item_label(self,e):
        if e.get('error'):
            state='检查失败'
        elif not e['mapping'].get('head'):
            state='需映射头部'
        elif e['report'].get('missing'):
            state='有贴图缺失'
        else:
            state='已检查'
        return e['name']+'\n'+state+'   ·   '+str(len(e['slots']))+' 个外观'

    def refresh(self,index):
        with QSignalBlocker(self.library):
            self.library.clear()
            for e in self.entries:
                item=QListWidgetItem(self.item_label(e))
                item.setSizeHint(QSize(140,62))
                item.setToolTip(e['path'])
                self.library.addItem(item)
            self.library.setCurrentRow(max(0,min(len(self.entries)-1,index)) if self.entries else -1)
        self.total.setText(str(len(self.entries)))
        self.select()

    def select(self,*_):
        self.loading=True
        e=self.current()
        self.pause()
        self.rescan.setEnabled(bool(e))
        self.remove.setEnabled(bool(e))
        self.tabs.setEnabled(bool(e))
        self.caption.setText(e['name'] if e else '动作预览')
        self.caption.setToolTip(e['path'] if e else '')
        self.details.setEnabled(bool(e))
        self.auto.setEnabled(bool(e and e['report']))
        for key,pick in self.pickers.items():
            pick.clear()
            pick.addItem('请选择头部' if key=='head' else '不使用','')
            if e and e['report']:
                vals=e['report']['morphs' if key in ('blink','smile') else 'bones']
                for v in vals:
                    if v:
                        pick.addItem(v,v)
                pick.setCurrentIndex(max(0,pick.findData(e['mapping'].get(key,''))))
        for k,s in self.sliders.items():
            val=e['settings'][k] if e else DEFAULTS[k]
            s.setValue(val)
            self.set_param(k,val)
        self.loading=False
        self.update_status()
        self.show_preview()

    def update_status(self):
        e=self.current()
        r=e and e['report']
        if r:
            summary=f"{len(r['bones'])} 根骨骼   ·   {len(r['morphs'])} 项表情   ·   {r['textures']} 张贴图"
            note='未映射头部' if not e['mapping'].get('head') else '头部已映射'
            summary+='\n'+note+('，缺少 '+str(len(r['missing']))+' 张贴图' if r['missing'] else '，贴图路径完整')
        elif e:
            summary='检查失败，请查看报告后重试。'
        else:
            summary='导入模型后会自动检查骨骼和贴图。'
        self.summary.setText(summary)
        self.preview.setEnabled(bool(e and e['mapping'].get('head') and not e.get('error')))
        if e:
            self.library.currentItem().setText(self.item_label(e))
        self.route.setText('当前模型已选 '+str(len(e['slots']) if e else 0)+' 个外观')
        taken={key for entry in self.entries if entry is not e for key in entry['slots']}
        selected=set(e['slots']) if e else set()
        with QSignalBlocker(self.slots):
            for n in range(self.slots.count()):
                item=self.slots.item(n)
                key=item.data(Qt.UserRole)
                item.setFlags(Qt.NoItemFlags if key in taken else Qt.ItemIsEnabled|Qt.ItemIsUserCheckable)
                item.setCheckState(Qt.Checked if key in selected else Qt.Unchecked)
        self.filter_targets()
        count=sum(len(entry['slots']) for entry in self.entries)
        self.count.setText(str(count)+' 个外观')
        self.install.setEnabled(bool(count))
        self.export.setEnabled(bool(count))

    def report(self):
        e=self.current()
        r=e['report']
        lines=[e['path'],'']
        if e.get('error'):
            lines+=[e['error'],'检查日志目录',str(self.home/'checks'/e['uid'])]
        elif r:
            lines+=[self.summary.text(),'未映射功能：'+'、'.join(BONES[k][0] for k,v in e['mapping'].items() if not v)]
            if r['missing']:
                lines+=['','缺失引用（含可选效果贴图）',*r['missing']]
        box=QMessageBox(self)
        box.setWindowTitle('检查报告')
        box.setTextFormat(Qt.PlainText)
        box.setText(e['name']+'\n'+self.summary.text())
        box.setDetailedText('\n'.join(lines))
        box.setInformativeText(e.get('error','')[:180] or '展开详细信息可查看模型路径、缺失贴图和未映射功能。')
        box.exec()

    def set_param(self,k,v):
        self.numbers[k].setText(str(v)+(' 次' if k=='blinks' else '°' if k=='yaw' else '%'))
        if not self.loading and self.current():
            self.current()['settings'][k]=v
            self.changed()

    def set_bone(self,k):
        if not self.loading and self.current():
            self.current()['mapping'][k]=self.pickers[k].currentData() or ''
            self.changed()
            self.update_status()

    def changed(self):
        self.pause()
        self.canvas.note='参数已变更  /  重新生成可更新画面'
        self.canvas.update()
        self.save()
        self.message('点击「生成动作预览」更新画面。打包会使用当前参数。')

    def remap(self):
        e=self.current()
        e['mapping']=mapping(e['report'])
        self.save()
        self.select()

    def reset_params(self):
        self.current()['settings']=DEFAULTS.copy()
        self.save()
        self.select()

    def apply_params(self):
        for e in self.entries:
            for k in ('turn','nod','breath','blinks','smile'):
                e['settings'][k]=self.current()['settings'][k]
        self.save()
        self.message('已将五项动作参数应用到全部模型，各自的镜头保持原样。')

    def filter_targets(self,*_):
        text=self.filter.text().strip().casefold()
        for i in range(self.slots.count()):
            it=self.slots.item(i)
            it.setHidden(text not in it.text().casefold() or (self.only.isChecked() and it.checkState()!=Qt.Checked))

    def assign(self,item):
        e=self.current()
        if e and not self.loading:
            k=item.data(Qt.UserRole)
            if item.checkState()==Qt.Checked and k not in e['slots']:
                e['slots'].append(k)
            elif item.checkState()!=Qt.Checked and k in e['slots']:
                e['slots'].remove(k)
            self.save()
            self.update_status()

    def clear_slots(self):
        self.current()['slots']=[]
        self.save()
        self.update_status()

    def forget(self):
        n=self.library.currentRow()
        if n>=0:
            self.entries.pop(n)
            self.save()
            self.refresh(n)
            self.message('已移出项目。源文件与已安装的 Mod 保持不变。')

    def advance(self):
        self.seek.setValue((self.seek.value()+1)%72)

    def pause(self):
        self.timer.stop()
        self.play.setText('播放')

    def toggle(self):
        if self.timer.isActive():
            self.pause()
        elif self.canvas.frames:
            self.timer.start()
            self.play.setText('暂停')

    def scrub(self,v):
        self.clock.setText(f'{v/12:.2f} / 6.00 s')
        self.canvas.pos=v
        self.canvas.update()

    def show_preview(self):
        e=self.current()
        self.pause()
        self.canvas.frames=[]
        self.canvas.note='待预览' if e else '示例  /  博丽灵梦'
        if e:
            d=self.home/'preview'/fingerprint(e)
            if (d/'result.json').is_file() and 'error' not in read(d/'result.json'):
                frames=[QPixmap(str(d/f'{i:03}.png')) for i in range(72)]
                if all(not f.isNull() for f in frames):
                    self.canvas.frames=frames
                    self.canvas.note='循环  /  12 fps'
        self.seek.setValue(0)
        self.play.setEnabled(bool(self.canvas.frames))
        self.seek.setEnabled(bool(self.canvas.frames))
        self.canvas.update()
        if self.canvas.frames:
            self.toggle()

    def start_preview(self):
        e=deepcopy(self.current())
        def work(status):
            status('Blender 正在渲染预览…')
            return run_blender(self.data,e,'preview',self.home/'preview'/fingerprint(e))
        def done(_):
            self.show_preview()
            self.message('预览已更新。可暂停或拖动进度条。')
        self.run(work,done)

    def choose(self):
        paths=QFileDialog.getOpenFileNames(self,'选择一个或多个 MMD 模型','','MMD 模型与压缩包 (*.pmx *.pmd *.zip)')[0]
        if paths:
            self.import_files(paths)

    def choose_dir(self):
        d=QFileDialog.getExistingDirectory(self,'选择模型文件夹')
        if d:
            self.import_files([d])

    def dragEnterEvent(self,event):
        if not self.task and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self,event):
        if not self.task:
            self.import_files([u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()])

    def recheck(self):
        self.import_files([],self.library.currentRow())

    def import_files(self,paths,retry=None):
        start=len(self.entries) if retry is None else retry
        def work(status):
            todo=[]
            seen={Path(e['path']).resolve() for e in self.entries}
            errors=[]
            if retry is not None:
                todo.append(deepcopy(self.entries[retry]))
            for raw in paths:
                p=Path(raw).resolve()
                status('正在读取 '+p.name)
                sandbox=''
                try:
                    if p.is_dir():
                        files=sorted(f for f in p.rglob('*') if f.suffix.lower() in MODELS and f.is_file())
                    elif p.suffix.lower()=='.zip':
                        sandbox=self.home/'imports'/uuid.uuid4().hex[:12]
                        files=unpack(p,sandbox)
                    elif p.suffix.lower() in MODELS:
                        files=[p]
                    else:
                        raise ValueError('仅支持 PMX、PMD、ZIP 或含模型的文件夹')
                    for file in files:
                        if file.resolve() not in seen:
                            todo.append(new_entry(file,sandbox))
                            seen.add(file.resolve())
                except Exception as ex:
                    errors.append(f'{p.name}  {ex}')
            for i,e in enumerate(todo,1):
                status(f"检查 {i}/{len(todo)}   {e['name']}")
                try:
                    scan(self.data,e,self.home)
                except Exception as ex:
                    e.update(error=str(ex),report={})
                    errors.append(e['name']+'  '+str(ex))
            return todo,errors
        def done(result):
            todo,errors=result
            if retry is None:
                self.entries.extend(todo)
            else:
                self.entries[start]=todo[0]
            self.save()
            self.refresh(start if todo else self.library.currentRow())
            self.tabs.setCurrentIndex(0)
            self.message(f'已检查 {len(todo)} 个模型。请检查映射和贴图后预览。' if todo else '没有新模型，已跳过重复路径。')
            if errors:
                QMessageBox.warning(self,'部分文件需要处理','\n'.join(errors[:6])[:900])
        self.run(work,done)

    def start_build(self,install):
        try:
            selected=validate(self.entries,self.catalog)
        except Exception as e:
            QMessageBox.warning(self,'暂时无法打包',str(e))
            return
        count=sum(len(e['slots']) for e in selected)
        text=f'将为 {len(selected)} 个模型打包 {count} 个外观。'
        if any(e['report'].get('missing') for e in selected):
            text+='\n部分模型缺少贴图，请确认已检查预览。'
        if install:
            text+='\n请先退出游戏。将完整更新工作室覆盖包，未选择的外观会恢复原有配置。旧包将自动备份。\n\n'+str(Path(self.data['game'])/'Mods/Enabled'/MOD)
        dlg=QMessageBox(self)
        dlg.setWindowTitle('打包并安装' if install else '导出覆盖包')
        dlg.setText(text)
        go=dlg.addButton('开始安装' if install else '导出 ZIP',QMessageBox.AcceptRole)
        dlg.addButton('取消',QMessageBox.RejectRole)
        dlg.exec()
        if dlg.clickedButton()!=go:
            return
        def done(path):
            self.message('安装完成，请重启游戏。' if install else '打包完成。')
            msg=QMessageBox(self)
            msg.setWindowTitle('已完成')
            msg.setText(('安装成功，重启游戏后生效。' if install else '已导出，可手动解压到 Mods/Enabled。')+'\n\n'+path)
            show=msg.addButton('打开目录',QMessageBox.AcceptRole)
            msg.addButton('完成',QMessageBox.RejectRole)
            msg.exec()
            if msg.clickedButton()==show:
                folder(Path(path).parent)
        self.run(lambda cb:build_project(self.data,selected,self.home,install,cb),done)

    def run(self,fn,done):
        if self.task:
            return
        self.pause()
        self.centralWidget().setEnabled(False)
        self.progress.show()
        self.task=t=Task(fn)
        t.progress.connect(self.message)
        def finish():
            self.centralWidget().setEnabled(True)
            self.progress.hide()
            self.task=None
            t.deleteLater()
            if t.error:
                (self.home/'last-error.log').write_text(t.details,encoding='utf8')
                self.message('操作未完成，请检查工作区日志。')
                QMessageBox.warning(self,'操作未完成',t.error[:780]+'\n\n详见工作区 last-error.log')
                return
            done(t.value)
        t.finished.connect(finish)
        t.start()

    def closeEvent(self,event):
        if self.task:
            self.message('后台任务尚未结束。完成后即可关闭窗口。')
            event.ignore()
        else:
            event.accept()


def main():
    app=QApplication(sys.argv)
    app.setFont(QFont('Microsoft YaHei UI',10))
    app.setStyle('Fusion')
    app.setStyleSheet((BASE/'assets/theme.qss').read_text(encoding='utf8'))
    try:
        window=Window(ROOT/'workspace')
    except Exception as ex:
        QMessageBox.critical(None,'启动失败','请把完整工具目录解压到可写位置，再检查工作区文件。\n'+str(ex))
        return 1
    window.show()
    return app.exec()


if __name__=='__main__':
    sys.exit(main())
