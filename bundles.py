"""Build Terra Invicta 2020.3 native mod bundles. No game file is modified."""
import hashlib
import re
import struct
import zlib
from copy import deepcopy
from pathlib import Path

import UnityPy
from attrs import evolve
from PIL import Image
from UnityPy.streams import EndianBinaryReader

def mp4_info(data):
    """Read the single silent H.264 track's exact dimensions, sample count and rate."""
    def box(parent, key):
        i = 0
        while i+8 <= len(parent):
            n, tag = struct.unpack_from('>I4s', parent, i)
            if n < 8 or n > len(parent)-i:
                raise ValueError(f'Invalid {tag!r} box')
            if tag == key:
                return parent[i+8:i+n]
            i += n
        raise ValueError(f'Missing MP4 {key!r} box')

    trak = box(box(memoryview(data), b'moov'), b'trak')
    w, h = struct.unpack('>II', box(trak, b'tkhd')[-8:])
    mdia = box(trak, b'mdia')
    mdhd = box(mdia, b'mdhd')
    scale = struct.unpack_from('>I', mdhd, 20 if mdhd[0] else 12)[0]
    stbl = box(box(mdia, b'minf'), b'stbl')
    count = struct.unpack_from('>I', box(stbl, b'stsz'), 8)[0]
    ticks = sum(n * dur for n, dur in struct.iter_unpack('>II', box(stbl, b'stts')[8:]))
    assert w == (1024 << 16) and h == (512 << 16) and b'avc1' in bytes(box(stbl,b'stsd'))
    assert count == 144 and ticks > 0 and count*scale/ticks == 24
    return count, count*scale/ticks


def image_stream(path):
    with Image.open(path) as src:
        image = src.convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    w, h = image.size
    levels = [image.tobytes()]
    while max(image.size) > 1:
        image = image.resize(tuple(max(t//2,1) for t in image.size), Image.Resampling.LANCZOS)
        levels.append(image.tobytes())
    return w, h, len(levels), b''.join(levels)


def sprite(tree, name, width, height, txid):
    """Full rectangle with Unity's two vertex streams, avoiding stock silhouette clipping."""
    tree['m_Name'] = name
    tree['m_Rect'].update(width=width, height=height)
    ids = struct.unpack('<4I', hashlib.sha256(name.encode()).digest()[:16])
    tree['m_RenderDataKey'] = ({f'data[{i}]': n for i,n in enumerate(ids)}, 21300000)
    rd = tree['m_RD']
    rd['texture']['m_PathID'] = txid
    rd['textureRect'] = tree['m_Rect'].copy()
    rd['textureRectOffset'] = dict(x=0., y=0.)
    rd['uvTransform'].update(y=width/2, w=height/2)
    rd['m_SubMeshes'][0].update(indexCount=6, vertexCount=4)
    rd['m_IndexBuffer'] = list(struct.pack('<6H', 3,0,1, 2,1,0))
    x, y = width/200., height/200.
    rd['m_VertexData'].update(m_VertexCount=4, m_DataSize=struct.pack(
        '<12f32x', -x,y,0, x,-y,0, x,y,0, -x,-y,0))
    tree['m_PhysicsShape'] = []
    return tree


def build(source, out, video, game, prefix="go_studio"):
    files = sorted(source.glob('*.mp4' if video else '*.png'), key=lambda x: x.name.lower())
    assert files and len({p.stem.lower() for p in files}) == len(files)
    assert all(re.fullmatch(r'[a-zA-Z0-9_-]+', p.stem) for p in files)
    bundle_name = prefix + ('_video' if video else '')
    template = 'charactervideos' if video else 'charactericons'
    # Only the version-specific Unity field layouts are retained. Rebuild all objects,
    # the complete preload and asset tables, the CAB id, and the resource stream.
    bundle = next(iter(UnityPy.load(str(game/'TerraInvicta_Data/StreamingAssets/AssetBundles'/template)).files.values()))
    sf = next(iter(bundle.files.values()))
    assert not sf.externals and sf.unity_version.startswith('2020.3.')
    schema = {kind:next(o for o in sf.objects.values() if o.type.name == kind)
              for kind in (['VideoClip'] if video else ['Texture2D','Sprite'])}
    defaults = {k:v.read_typetree() for k,v in schema.items()}
    ab = sf.objects[1]
    sf.objects = {1:ab}
    root = ab.read_typetree()
    preload, entries, resources, paths = [], [], bytearray(), []
    root.update(m_Name=bundle_name, m_AssetBundleName=bundle_name, m_PreloadTable=preload, m_Container=entries)
    cab = 'CAB-' + hashlib.sha256(bundle_name.encode()).hexdigest()[:32]
    stream = cab + ('.resource' if video else '.resS')
    archive = f'archive:/{cab}/{stream}'

    def append(kind, tree):
        pid = len(sf.objects)+1
        obj = evolve(schema[kind], path_id=pid)
        obj.save_typetree(tree)
        sf.objects[pid] = obj
        return {'m_FileID':0, 'm_PathID':pid}

    for path in files:
        name = path.stem
        key = 'assets/touhou/' + name.lower()
        offset = len(resources)
        first = len(preload)
        if video:
            data = path.read_bytes()
            count, fps = mp4_info(data)
            vt = deepcopy(defaults['VideoClip'])
            vt.update(m_Name=name, m_OriginalPath=f'Assets/Touhou/{name}.m4v',
                      m_FrameRate=fps, m_FrameCount=count, m_HasSplitAlpha=True)
            vt['m_ExternalResources'] = dict(m_Source=archive, m_Offset=offset, m_Size=len(data))
            preload.append(append('VideoClip', vt))
            key += '.webm'
        else:
            w,h,levels,data = image_stream(path)
            tt = deepcopy(defaults['Texture2D'])
            tt.update(m_Name=name, m_Width=w, m_Height=h, m_TextureFormat=4,
                      m_MipCount=levels, m_CompleteImageSize=len(data),
                      m_StreamData=dict(offset=offset, size=len(data), path=archive))
            tt['m_TextureSettings']['m_MipBias'] = 0.
            tx = append('Texture2D', tt)
            sp = sprite(deepcopy(defaults['Sprite']), name, w, h, tx['m_PathID'])
            preload.extend([tx,append('Sprite', sp)])
            key += '.png'
        for ref in preload[first:]:
            entries.append((key, dict(preloadIndex=first, preloadSize=len(preload)-first, asset=ref)))
        paths.append(key)
        resources.extend(data)
        resources.extend(bytes(-len(resources)%16))
    ab.save_typetree(root)
    rf = EndianBinaryReader(bytes(resources))
    rf.flags = 0
    sf.name = cab
    sf.cab_file = cab
    bundle.files = {cab:sf, stream:rf}
    crc = zlib.crc32(resources, zlib.crc32(sf.save()))
    packed = bundle.save(packer='original')
    out.mkdir(exist_ok=True, parents=True)
    dest = out/bundle_name
    dest.write_bytes(packed)
    # Native ModTemplateManager discovers files only by a sibling .manifest marker.
    classes = [329] if video else [28,213]
    manifest = ['ManifestFileVersion: 0', f'CRC: {crc}', 'ClassTypes:']
    for c in classes:
        manifest.extend([f'- Class: {c}', '  Script: {instanceID: 0}'])
    manifest.extend(['Assets:', *['- '+p for p in paths], 'Dependencies: []'])
    dest.with_suffix('.manifest').write_text('\n'.join(manifest)+'\n',encoding='utf8')
    print(f'{dest}: {len(files)} assets, {len(packed):,} bytes')
    return dest, files


def verify(dest, files):
    bundle = next(iter(UnityPy.load(str(dest)).files.values()))
    sf, stream = bundle.files.values()
    manifest = sf.objects[1].read_typetree()
    assert manifest['m_Name'] == manifest['m_AssetBundleName'] == dest.name
    target = {p.stem.lower():p for p in files}
    seen = set()
    assert len(sf.objects) == 1+len(manifest['m_Container'])
    for key, entry in manifest['m_Container']:
        name = Path(key).stem
        path = target[name]
        o = sf.objects[entry['asset']['m_PathID']]
        tree = o.read_typetree()
        assert tree['m_Name'] == path.stem
        kind = o.type.name
        assert (name,kind) not in seen
        seen.add((name, kind))
        refs = manifest['m_PreloadTable'][entry['preloadIndex']:entry['preloadIndex']+entry['preloadSize']]
        assert entry['asset'] in refs
        if kind == 'Sprite':
            assert tree['m_RD']['texture'] in refs
            assert tree['m_RD']['m_VertexData']['m_VertexCount'] == 4
        elif kind == 'Texture2D':
            src = tree['m_StreamData']
            stream.Position = src['offset']
            assert tree['m_TextureFormat'] == 4 and src['size'] == tree['m_CompleteImageSize']
            assert src['path'].endswith('/'+sf.name+'.resS')
            with Image.open(path) as src:
                assert src.size == (tree['m_Width'], tree['m_Height'])
                pixels = src.convert('RGBA').transpose(Image.Transpose.FLIP_TOP_BOTTOM).tobytes()
                assert stream.read(len(pixels)) == pixels
        else:
            data = path.read_bytes()
            src = tree['m_ExternalResources']
            stream.Position = src['m_Offset']
            assert kind=='VideoClip' and tree['m_HasSplitAlpha']
            assert stream.read(src['m_Size'])==data
            assert mp4_info(data)==(tree['m_FrameCount'],tree['m_FrameRate'])
    assert seen == {(p.stem.lower(),k) for p in files for k in (['VideoClip'] if p.suffix.lower()=='.mp4' else ['Sprite','Texture2D'])}
    print(f'Verified {len(seen)} independent typed assets against source files.')
