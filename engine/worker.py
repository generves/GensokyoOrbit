"""Run only under Blender 5.1 with MMD Tools enabled. JSON in, local assets out."""
import sys
import json
import math
import traceback
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

base = Path(__file__).resolve().parent
sys.path[:0] = [str(base), str(base/'vendor')]
jobpath = Path(sys.argv[sys.argv.index('--') + 1])
job = json.loads(jobpath.read_text(encoding='utf8'))
out = jobpath.parent


def inspect(path):
    from bl_ext.blender_org.mmd_tools.core import pmd, pmx
    modern = path.suffix.lower() == '.pmx'
    obj = (pmx if modern else pmd).load(str(path))
    if not obj.bones or not obj.materials:
        raise ValueError('没有可读取的骨骼或材质，请检查模型文件')
    refs = set()
    if modern:
        refs.update(t.path for t in obj.textures if t.path)
    else:
        for m in obj.materials:
            refs.update(p for p in (m.texture_path, m.sphere_path) if p)
    missing = []
    for name in sorted(refs):
        if name.replace('\\','/').startswith('//'):
            raise ValueError('不支持网络贴图，请将资源放入本地文件夹')
        file = (path.parent / name).resolve()
        if job.get('sandbox') and not file.is_relative_to(Path(job['sandbox']).resolve()):
            raise ValueError('贴图指向了压缩包以外的路径，请修正模型')
        if not file.is_file():
            missing.append(str(file))
    return dict(name=obj.name or path.stem, bones=[b.name for b in obj.bones],
                morphs=[m.name for m in obj.morphs], textures=len(refs), missing=missing)


def rotate(bone, angle, axis):
    q = bone.bone.matrix_local.to_quaternion()
    bone.rotation_mode = 'QUATERNION'
    bone.rotation_quaternion = q.inverted() @ Quaternion(axis, math.radians(angle)) @ q @ bone.rotation_quaternion


def render(path, preview):
    import numpy as np
    from PIL import Image
    from draw import Renderer, encode, gl
    cfg = job['settings']
    bpy.ops.wm.read_homefile(use_empty=True)
    if bpy.ops.mmd_tools.import_model(filepath=str(path),types={'MESH','ARMATURE','MORPHS'},
            log_level='WARNING', clean_model=False, remove_doubles=False) != {'FINISHED'}:
        raise ValueError('MMD Tools 未能完成导入')
    scene = bpy.context.scene
    arm = next(o for o in scene.objects if o.type == 'ARMATURE')
    mesh = max((o for o in scene.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
    raw = {b.mmd_bone.name_j or b.name:b for b in arm.pose.bones}
    controls = {k:raw[v] for k,v in job['mapping'].items() if v in raw}
    if 'head' not in controls:
        raise ValueError('未找到头部骨骼，请在骨骼映射中指定头部')
    for name, sign in [('arm_l',1),('arm_r',-1)]:
        if name in controls:
            b = controls[name]
            v = b.tail-b.head
            rotate(b,sign*(79-math.degrees(math.atan2(-v.z,abs(v.x)))),(0,1,0))
    rotate(controls['head'], cfg['yaw']*.42, (0,0,1))
    bpy.context.view_layer.update()
    mesh.data.polygons.foreach_set('use_smooth',np.ones(len(mesh.data.polygons),dtype=bool))
    mesh.data.update()
    head = controls['head'].head
    if head.z <= 0:
        raise ValueError('头部高度异常，请检查骨骼映射和模型原点')
    if 'eye_l' in controls and 'eye_r' in controls:
        l,r = controls['eye_l'].head, controls['eye_r'].head
        eyes, gap = (l+r)*.5, (l-r).length
    else:
        eyes, gap = head+Vector((0,-.055,.065))*head.z, head.z*.053
    if not .026 < gap/head.z < .10:
        gap=head.z*.053
    verts=np.empty((len(mesh.data.vertices),3),dtype=np.float32)
    mesh.data.vertices.foreach_get('co',verts.ravel())
    top=float(verts[:,2].max())
    if not gap < top-eyes.z < gap*9:
        top=eyes.z+gap*2.65
    height=max((top-eyes.z)*2.46, gap*8.4, head.z*.394)
    scale=height*100/cfg['zoom']
    a=math.radians(cfg['yaw'])
    direction=Vector((math.sin(a),-math.cos(a),.019)).normalized()
    view=(-direction).to_track_quat('-Z','Y')
    x=.5+cfg['x']/100
    y=.051+(top-eyes.z)/height+cfg['y']/100
    target=eyes+view@Vector(((.5-x)*scale,(y-.5)*scale,0))
    camera=bpy.data.cameras.new('Portrait')
    cam=bpy.data.objects.new('Portrait',camera)
    scene.collection.objects.link(cam)
    scene.camera=cam
    camera.type='ORTHO'
    camera.ortho_scale=scale
    cam.location=target+direction*scale*5
    cam.rotation_euler=view.to_euler()
    renderer=Renderer(mesh)
    keys=mesh.data.shape_keys.key_blocks if mesh.data.shape_keys else {}
    blink=keys.get(job['mapping'].get('blink',''))
    smile=keys.get(job['mapping'].get('smile',''))
    rest={k:b.rotation_quaternion.copy() for k,b in controls.items()}
    def turn(name,angle,axis):
        if name in controls:
            rotate(controls[name],angle,axis)
    def step(v):
        v=min(1.,max(0.,v))
        return v*v*(3-2*v)
    def pose(t):
        for k,q in rest.items():
            controls[k].rotation_quaternion=q
        phase=math.tau*t
        breath=math.sin(phase*2)*cfg['breath']/100
        def pulse(l,r,w):
            return step((t-l)/w)-step((t-r)/w)
        look=(pulse(.10,.44,.14)-.5*pulse(.65,.81,.1))*cfg['turn']/100
        nod=math.exp(-((t-.54)/.054)**2)*cfg['nod']/100
        turn('head',6.2*look+1.2*math.sin(phase)*cfg['turn']/100,(0,0,1))
        turn('head',-3.5*nod+.9*breath,(1,0,0))
        turn('head',-2.2*look+breath,(0,1,0))
        turn('neck',1.25*look,(0,0,1))
        turn('chest',.68*breath,(1,0,0))
        turn('chest',.9*look,(0,0,1))
        turn('eyes',-2.5*look,(0,0,1))
        if blink:
            blink.value=max((max(0,1-abs(t-(j+.5)/cfg['blinks'])/.027)
                             for j in range(cfg['blinks'])),default=0)
        if smile:
            smile.value=cfg['smile']/100*pulse(.16,.65,.18)
        bpy.context.view_layer.update()
    for f in range(-36,0):
        pose(f/36)
    def still(size):
        a=gl.simple_framebuffer((size,size),components=4,samples=4)
        b=gl.simple_framebuffer((size,size),components=4)
        try:
            return Image.frombytes('RGBa',(size,size),renderer.draw(a,b)).convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        finally:
            a.release()
            b.release()
    pose(0)
    still(1024).save(out/'portrait.png')
    frames=72 if preview else 144
    proc=None if preview else encode(out/'idle.mp4',24,job['ffmpeg'])
    try:
        for f in range(frames):
            pose(f/frames)
            if preview:
                still(352).save(out/f'{f:03}.png',compress_level=1)
            else:
                proc.stdin.write(renderer.draw())
    finally:
        if proc:
            proc.stdin.close()
            if proc.wait()!=0:
                raise RuntimeError('FFmpeg 编码失败，请检查编码器和空间')
    return dict(x=x,y=y,gap=gap/scale,frames=frames)


def main():
    try:
        from bl_ext.blender_org.mmd_tools.core import pmx
    except ImportError:
        raise RuntimeError('请在 Blender 中安装并启用 MMD Tools（blender.org 扩展）')
    path=Path(job['path'])
    report=inspect(path)
    if job['mode']!='scan':
        report.update(render(path,job['mode']=='preview'))
    return report


try:
    result=main()
except Exception as e:
    traceback.print_exc()
    result={'error':str(e) or type(e).__name__}
(out/'result.json').write_text(json.dumps(result,ensure_ascii=False),encoding='utf8')
