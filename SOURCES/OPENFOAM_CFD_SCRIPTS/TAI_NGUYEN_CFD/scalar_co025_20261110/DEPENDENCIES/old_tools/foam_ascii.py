"""Read strict Foundation14 ASCII lists and patch fields; never run CFD."""
import re
import numpy as np
from guardian import require

def list_array(text,width=1,dtype=float):
    match=re.search(r'(?:^|\n)\s*(\d+)\s*\(\s*',text)
    require(match is not None,'ASCII list count missing')
    count=int(match[1]);body=text[match.end():text.rfind(')')]
    if width==4 and dtype is int:
        require(len(re.findall(r'\b4\s*\(',body))==count,'Only quadrilateral faces accepted')
        body=re.sub(r'\b4\s*\(','(',body)
    values=np.fromstring(body.replace('(',' ').replace(')',' '),sep=' ',dtype=dtype)
    require(values.size==count*width and np.isfinite(values).all(),'Invalid ASCII list length/values')
    return values.reshape(count,width) if width>1 else values

def field_values(text,count,vector=False):
    width=3 if vector else 1;key='internalField' if re.search(r'\binternalField\b',text) else 'value'
    match=re.search(r'\b'+key+r'\s+uniform\s+([^;]+);',text)
    if match:
        values=np.fromstring(match[1].replace('(',' ').replace(')',' '),sep=' ')
        require(values.size==width and np.isfinite(values).all(),'Invalid uniform values')
        return np.tile(values,(count,1)) if vector else np.full(count,values[0])
    match=re.search(r'\b'+key+r'\s+nonuniform\s+List<\w+>\s*',text)
    require(match is not None,'Missing field values')
    values=list_array('\n'+text[match.end():text.find(';',match.end())],width)
    require(len(values)==count,'Field count differs')
    return values

def patch_block(text,name):
    match=re.search(r'\b'+re.escape(name)+r'\s*\{',text);require(match is not None,'Missing patch '+name)
    start=match.end();depth=1
    for i in range(start,len(text)):
        depth+=(text[i]=='{')-(text[i]=='}')
        if not depth:return text[start:i]
    raise ValueError('Unclosed patch')

def boundary_info(path):
    text=path.read_text();names=re.findall(r'(?m)^\s*([A-Za-z_][A-Za-z0-9_]*)\s*\n\s*\{',text)
    result={}
    for name in names:
        if name=='FoamFile':continue
        block=patch_block(text,name)
        start=re.search(r'\bstartFace\s+(\d+)\s*;',block)
        count=re.search(r'\bnFaces\s+(\d+)\s*;',block)
        if start and count:
            result[name]={'start':int(start[1]),'count':int(count[1]),'type':re.search(r'\btype\s+(\w+)\s*;',block)[1]}
    require(result,'No mesh patches')
    return result

def face_geometry(mesh):
    points=list_array((mesh/'points').read_text(),3)
    faces=list_array((mesh/'faces').read_text(),4,int)
    owners=list_array((mesh/'owner').read_text(),dtype=int)
    neighbours=list_array((mesh/'neighbour').read_text(),dtype=int)
    p=points[faces]
    sf=.5*np.cross(p,np.roll(p,-1,axis=1)).sum(axis=1)
    return {'centers':p.mean(axis=1),'area':np.linalg.norm(sf,axis=1),'Sf':sf,
            'ylo':p[:,:,1].min(axis=1),'yhi':p[:,:,1].max(axis=1),
            'xlo':p[:,:,0].min(axis=1),'xhi':p[:,:,0].max(axis=1),
            'owners':owners,'neighbours':neighbours,'patches':boundary_info(mesh/'boundary')}

def patch_scalar(text,patch,count,internal,owners):
    block=patch_block(text,patch)
    if re.search(r'\bvalue\s+(?:uniform|nonuniform)\b',block):return field_values(block,count)
    require(re.search(r'\btype\s+zeroGradient\s*;',block) is not None,'Unsupported omitted boundary values')
    return internal[owners]
