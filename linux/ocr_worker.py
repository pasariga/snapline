"""Private offline Tesseract preview worker. No model auto-download."""
from __future__ import annotations
import argparse, csv, hashlib, io, json, os, re, subprocess, sys
from pathlib import Path
from PIL import Image


import ctypes as c
import errno
import socket

def enforce():
    lib=c.CDLL('libseccomp.so.2')
    lib.seccomp_init.argtypes=[c.c_uint32]; lib.seccomp_init.restype=c.c_void_p
    lib.seccomp_syscall_resolve_name.argtypes=[c.c_char_p]; lib.seccomp_syscall_resolve_name.restype=c.c_int
    lib.seccomp_rule_add.argtypes=[c.c_void_p,c.c_uint32,c.c_int,c.c_uint]; lib.seccomp_rule_add.restype=c.c_int
    lib.seccomp_load.argtypes=[c.c_void_p];lib.seccomp_load.restype=c.c_int
    lib.seccomp_release.argtypes=[c.c_void_p]
    ctx=lib.seccomp_init(0x7fff0000)
    if not ctx:raise RuntimeError('Could not initialize network embargo')
    try:
        for name in (b'socket', b'socketcall', b'io_uring_setup', b'io_uring_enter'):
            nr=lib.seccomp_syscall_resolve_name(name)
            if nr>=0 and lib.seccomp_rule_add(ctx,0x00050000|errno.EPERM,nr,0)!=0:
                raise RuntimeError(f'Could not block {name}')
        if lib.seccomp_load(ctx)!=0:raise RuntimeError('Could not load network embargo')
    finally:
        lib.seccomp_release(ctx)
    try:
        with socket.socket():pass
    except PermissionError:pass
    else:raise RuntimeError('Network embargo self-test failed')
TRUSTED = {
'eng':'7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2',
'chi_sim':'a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730',
}
class ModelError(Exception):
    def __init__(self, reason, model=None):
        self.reason, self.model = reason, model

def verify_models(model_dir, language):
    if not model_dir.is_dir():
        raise ModelError('model_directory_missing')
    for name in language.split('+'):  # restricted by argparse
        try:
            with (model_dir / (name + '.traineddata')).open('rb') as f:
                digest = hashlib.sha256()
                for part in iter(lambda: f.read(262144), b''):
                    digest.update(part)
        except FileNotFoundError:
            raise ModelError('model_missing', name)
        except OSError:
            raise ModelError('model_unreadable', name)
        if digest.hexdigest() != TRUSTED[name]:
            raise ModelError('model_hash_mismatch', name)
def tess(im, language, psm, model_dir):
    b=io.BytesIO();im.save(b,'PNG')
    cmd=['/usr/bin/tesseract','stdin','stdout','--tessdata-dir',str(model_dir),'-l',language,'--psm',str(psm),'-c','tessedit_create_tsv=1']
    r=subprocess.run(cmd,input=b.getvalue(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=12,check=True,
                     env={**os.environ,'OMP_THREAD_LIMIT':'1'})
    rows=[]
    for q in csv.DictReader(io.StringIO(r.stdout.decode('utf8')),delimiter='\t'):
        if q['text'] and q['text'].strip() and float(q['conf'])>=0:
            rows.append((tuple(q[k] for k in ('page_num','block_num','par_num','line_num')),
                         q['text'].strip(),float(q['conf']),tuple(int(q[k]) for k in ('left','top','width','height'))))
    lines=[]
    for key,word,score,_ in rows:
        if not lines or lines[-1][0]!=key:lines.append((key,[]))
        lines[-1][1].append(word)
    return (re.sub(r'(?<=[\u3400-\u9fff]) +(?=[\u3400-\u9fff])','', '\n'.join(' '.join(words) for _,words in lines)),
            [round(x[2],2) for x in rows], len({key[1] for key,_,_,_ in rows}),
            repeated_gutter(rows,im.width), ambiguous_blocks(rows))


def ambiguous_blocks(tokens):
    tops={};bottoms={}
    for key,_,_,(_,y,_,h) in tokens:
        block=key[1]
        tops[block]=min(tops.get(block,y),y)
        bottoms[block]=max(bottoms.get(block,y+h),y+h)
    # Sequential vertically stacked paragraphs are allowed. Overlapping block
    # positions, or blocks not ordered top-to-bottom, cannot be merged safely.
    return any(bottoms[a]>tops[b]+2 for a,b in zip(tops,list(tops)[1:]))
def repeated_gutter(tokens,width):
    """Wide common empty gutter crossing two matched physical rows is ambiguous."""
    by_line={}
    for key,_,_,box in tokens:by_line.setdefault(key,[]).append(box)
    gaps=[]
    for words in by_line.values():
        words.sort()
        for a,b in zip(words,words[1:]):
            start=max(a[0]+a[2],.20*width)
            end=min(b[0],.85*width)
            if end-start < max(.10*width,3*max(a[3],b[3])):
                continue
            y=(a[1]+b[1])/2
            if any(min(end,r)-max(start,l)>.06*width and abs(y-old_y)>=max(a[3],b[3])*.7
                   for l,r,old_y in gaps):
                return True
            gaps.append((start,end,y))
    return False


def groups(values):
    out=[]
    for n in values:
        if out and out[-1][-1]+1==n:out[-1].append(n)
        else:out.append([n])
    return [q[len(q)//2] for q in out]
def run_lengths(row):
    longest=(0,-1);start=None
    for i,v in enumerate([*row,False]):
        if v and start is None:start=i
        if not v and start is not None:
            if i-start>longest[1]-longest[0]+1:longest=(start,i-1)
            start=None
    return longest
def grid_coordinates(im):
    """Only a complete, isolated, dark orthogonal grid; no merges/skew or inferential table."""
    W,H=im.size
    if W*H>2_000_000 or W<250 or H<120:return None,'unsupported raster size'
    b=im.convert('L').point(lambda z: 1 if z<90 else 0)
    p=b.load()
    matches=[]
    for y in range(H):
        a,c=run_lengths([p[x,y] for x in range(W)])
        if c-a+1>=W*.65:matches.append((y,a,c))
    ys=groups([r[0] for r in matches])
    if not 3<=len(ys)<=13:return None,'no complete ruled horizontal grid'
    spans={r[0]:r[1:] for r in matches}; x0,x1=spans[ys[0]]
    if any(max(abs(x0-spans[y][0]),abs(x1-spans[y][1]))>2 for y in ys):
        return None,'inconsistent horizontal extent'
    h=ys[-1]-ys[0]+1
    if h<100 or min(b-a for a,b in zip(ys,ys[1:]))<28:return None,'rows too short'
    cols=[]
    for x in range(x0,x1+1):
        amount=sum(p[x,y] for y in range(ys[0],ys[-1]+1))
        if amount>=h*.54:cols.append(x)
    xs=groups(cols)
    if not 3<=len(xs)<=9 or abs(xs[0]-x0)>2 or abs(xs[-1]-x1)>2:
        return None,'no complete ruled vertical grid'
    if min(b-a for a,b in zip(xs,xs[1:]))<38:return None,'columns too narrow'
    if any(sum(p[x,y] for y in range(a,b+1))<(b-a+1)*.985 for x in xs for a,b in zip(ys,ys[1:])):
        return None,'interrupted rule: merge or ambiguous grid'
    # Reject obvious separate material; permit a few anti-aliased border pixels.
    outside=sum(p[x,y] for y in range(H) for x in range(W)
                if x<x0-4 or x>x1+4 or y<ys[0]-4 or y>ys[-1]+4)
    if outside>20:return None,'visible material outside the isolated grid'
    return (xs,ys),None
def propose(im,kind,lang,model_dir):
    if kind=='unknown':return {'state':'unknown','reason':'layout/code order not established','kind':kind}
    if kind=='grid':
        coords,err=grid_coordinates(im)
        if err:return {'state':'unknown','reason':err,'kind':kind}
        xs,ys=coords; rows=[]; conf=[]
        if (len(xs)-1)*(len(ys)-1)>24:
            return {'state':'unknown','reason':'grid exceeds 24-cell review limit','kind':kind}
        for t,b in zip(ys,ys[1:]):
            row=[]
            for l,r in zip(xs,xs[1:]):
                txt,c,_,_,_=tess(im.crop((l+7,t+7,r-7,b-7)),lang,7,model_dir)
                if not txt.strip() or not c or min(c)<50:
                    return {'state':'unknown','reason':'blank, unreadable or low-score grid cell',
                            'cell':[len(rows)+1,len(row)+1],'lowest_ocr_score':min(c,default=None),'kind':kind}
                row.append(txt.replace('\n',' '));conf.append(min(c))
            rows.append(row)
        return {'state':'review','kind':kind,'rows':rows,'word_confidence_min_by_cell':conf,
                'xs':xs,'ys':ys,'rule':'rectangular, explicit ruled, no empty cells'}
    # Auto segmentation allows only a non-overlapping vertical chain of
    # blocks and rejects a repeated gutter even when Tesseract joins rows.
    txt,c,blocks,gutter,ambiguity=tess(im,lang,3,model_dir)
    if not txt or not c:
        return {'state':'unknown','kind':kind,'reason':'no readable text'}
    if ambiguity or gutter:
        return {'state':'unknown','kind':kind,'reason':'multiple text blocks or possible columns',
                'blocks':blocks,'recurring_gutter':gutter}
    if min(c)<40:
        return {'state':'unknown','kind':kind,'reason':'low OCR token score','lowest_ocr_score':min(c)}
    return {'state':'review','kind':kind,'text':txt,'word_confidence':c}


def main():
    parser=argparse.ArgumentParser(description='One selected Snapline picture, evaluated offline.')
    parser.add_argument('--models',type=Path,required=True)
    parser.add_argument('--mode',choices=('text','grid'),required=True)
    parser.add_argument('--language',choices=('eng','chi_sim','eng+chi_sim'),required=True)
    args=parser.parse_args()
    os.setsid()  # separate group for cancellation, including the Tesseract subprocess
    enforce()
    verify_models(args.models,args.language)
    png=sys.stdin.buffer.read(24_000_001)
    if not 0<len(png)<=24_000_000:raise ValueError('Picture exceeds OCR cap')
    with Image.open(io.BytesIO(png),formats=('PNG',)) as source:
        if source.width*source.height>8_000_000 or getattr(source,'n_frames',1)!=1:
            raise ValueError('Picture exceeds OCR cap')
        result=propose(source.convert('RGB'),args.mode,args.language,args.models)
    print(json.dumps(result,ensure_ascii=False))


if __name__=='__main__':
    try:
        main()
    except ModelError as exc:
        print(json.dumps({'state':'unavailable','reason':exc.reason,'model':exc.model}))
    except FileNotFoundError:
        print(json.dumps({'state':'unavailable','reason':'engine_missing'}))
    except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
        print(json.dumps({'state':'unavailable','reason':'offline_run_failed'}))
