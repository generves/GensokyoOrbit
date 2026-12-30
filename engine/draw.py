"""Blender depsgraph evaluation and MSAA portrait rendering, Windows OpenGL."""
import bpy
import numpy as np
import subprocess
import moderngl as mg
from PIL import Image

from bl_ext.blender_org.mmd_tools.core.pmx.importer import PMXImporter
# Recompute animated normal vectors from geometry in draw(). Skip duplicate split normals.
PMXImporter._PMXImporter__assignCustomNormals=lambda *args:None
gl=mg.create_standalone_context(require=330)
gl.gc_mode='auto'
shader=gl.program(vertex_shader="""#version 330
uniform mat4 mvp;
in vec3 pos; in vec3 norm; in vec2 uv;
out vec3 n; out vec2 coord;
void main(){
gl_Position=mvp*vec4(pos,1.); n=norm; coord=uv;
}""",fragment_shader="""#version 330
in vec3 n; in vec2 coord;
uniform sampler2D tex;
uniform vec4 tint;
uniform vec3 eye;
out vec4 result;
void main(){
vec4 image=texture(tex,coord);
float alpha=image.a*tint.a;
if(alpha<.38) discard;
vec3 normal=normalize(n);
if(dot(normal,eye)<0) normal=-normal;
float d=dot(normal,vec3(-.38,-.70,.60));
vec3 light=mix(vec3(.43,.38,.55),vec3(.67,.62,.72),clamp((d+1.)/1.02,0.,1.));
light=mix(light,vec3(.95,.93,.96),clamp((d-.02)/.12,0.,1.));
light=mix(light,vec3(1.20,1.16,1.13),clamp((d-.14)/.86,0.,1.));
vec3 c=pow(image.rgb,vec3(2.2))*tint.rgb*light;
float rim=pow(max(0.,1.-dot(normal,eye)),3.8);
c+=(1.-c)*vec3(.16,.22,.34)*rim;
result=vec4(pow(c,vec3(1./2.2)),1.);
}""")
sz=(512,512)
ms=gl.simple_framebuffer(sz,components=4,samples=8)
resolved=gl.simple_framebuffer(sz,components=4)
white=gl.texture((1,1),4,b'\xff'*4)
def getdata(collection,key,n=1,dtype='f4'):
    data=np.empty(len(collection)*n,dtype=dtype)
    collection.foreach_get(key,data)
    return data if n==1 else data.reshape((-1,n))

def loadtex(image):
    try:
        with Image.open(bpy.path.abspath(image.filepath)) as im:
            if max(im.size)>2048: im.thumbnail((2048,2048))
            pixels=im.convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            if image.depth not in (32,64,128): pixels.putalpha(255)
            tex=gl.texture(pixels.size,4,pixels.tobytes())
    except Exception:
        arr=np.empty(len(image.pixels),dtype='f4')
        image.pixels.foreach_get(arr)
        arr=arr.reshape(-1,4)
        arr[:,:3]=np.power(np.clip(arr[:,:3],0,1),1/2.2)
        tex=gl.texture(tuple(image.size),4,(arr*255).astype('u1').tobytes())
    tex.build_mipmaps()
    return tex

class Renderer:
    def __init__(self,ob):
        bpy.context.view_layer.update()
        scene=bpy.context.scene
        cam=scene.camera
        self.ob=ob
        self.dg=bpy.context.evaluated_depsgraph_get()
        self.ev=ob.evaluated_get(self.dg)
        me=self.ev.data
        me.calc_loop_triangles()
        index=getdata(me.loop_triangles,'vertices',3,'i4')
        uv=np.zeros((len(me.vertices),2),dtype='f4')
        if me.uv_layers.active:
            uv[getdata(me.loops,'vertex_index',dtype='i4')]=getdata(me.uv_layers.active.data,'uv',2)
        mat=getdata(me.loop_triangles,'material_index',dtype='i4')
        self.pos=gl.buffer(reserve=len(me.vertices)*12,dynamic=True)
        self.norm=gl.buffer(reserve=len(me.vertices)*12,dynamic=True)
        self.uv=gl.buffer(uv)
        self.idx=gl.buffer(index[np.argsort(mat,kind='stable')])
        self.vao=gl.vertex_array(shader,[(self.pos,'3f','pos'),(self.norm,'3f','norm'),(self.uv,'2f','uv')],index_buffer=self.idx)
        self.batches=[]
        images={}
        start=0
        for i,m in enumerate(me.materials):
            count=int((mat==i).sum())*3
            mm=m.mmd_material
            img=next((n.image for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image and n.image.size[0]>0),None)
            hidden=m.name=='人魂' or any(k in m.name for k in ['頬染','頬の赤','頬紅','赤面','黒射線','青射線','表情','汗と涙','ガーン','青ざめ','前髪シャドウ','暗い顔','顔グラデ絶望','biaoq','髪影','ヤンデレ'])
            if mm.alpha>.01 and count and not hidden:
                if img and img.name not in images:images[img.name]=loadtex(img)
                tex=images[img.name] if img else white
                color=tuple(max(0,min(1,.55*d+a))**(1.55 if img else 1.8) for d,a in zip(mm.diffuse_color,mm.ambient_color))+(mm.alpha,)
                self.batches.append((start,count,tex,color,m.name in ('輪郭','体_輪郭')))
            start+=count
        p=cam.calc_matrix_camera(self.dg,x=512,y=512)
        view=cam.matrix_world.inverted()
        shader['eye'].value=tuple(view[2][:3])
        shader['mvp'].write(np.array(p@view@ob.matrix_world,dtype='f4').T.copy())
        gl.enable_only(mg.DEPTH_TEST)
        gl.depth_func='<='
    def draw(self,out=ms,dst=resolved):
        bpy.context.view_layer.update()
        verts=self.ev.data.vertices
        self.pos.write(getdata(verts,'co',3))
        self.norm.write(getdata(verts,'normal',3))
        out.use()
        out.clear(0,0,0,0)
        for start,count,tex,color,cull in self.batches:
            if cull:gl.enable(mg.CULL_FACE)
            tex.use(0)
            shader['tint'].value=color
            self.vao.render(vertices=count,first=start)
            if cull:gl.disable(mg.CULL_FACE)
        gl.copy_framebuffer(dst,out)
        return dst.read(components=4)

def encode(path,fps,ffmpeg):
    return subprocess.Popen([ffmpeg,'-v','error','-y','-f','rawvideo','-pix_fmt','rgba','-s','512x512','-r',str(fps),'-i','-','-filter_complex','vflip,split[fg][a];[a]alphaextract,format=rgb24[mask];[fg]format=rgb24[col];[col][mask]hstack,format=yuv420p','-c:v','libx264','-profile:v','baseline','-crf','17','-threads','3','-preset','veryfast','-movflags','+faststart',str(path)],stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
