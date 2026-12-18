"""Three pinned-model states plus independent OOXML/Writer oracle."""
import hashlib, io, json, os, pathlib, resource, shutil, subprocess, sys, tempfile, time
from xml.etree import ElementTree as E
from zipfile import ZipFile
from PIL import Image

base=pathlib.Path('/opt/check')
img_path=base/'fixtures/08-grid-en.png'
out=pathlib.Path('/out')
models=pathlib.Path(os.environ['SNAPLINE_OCR_MODEL_DIR'])
verified=pathlib.Path('/opt/pinned-models')
worker=pathlib.Path('/usr/lib/snapline-preview/ocr_worker.py')
W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
T='{urn:oasis:names:tc:opendocument:xmlns:table:1.0}'
D='{urn:oasis:names:tc:opendocument:xmlns:drawing:1.0}'
BEFORE=[['ITEM','COUNT','STATUS'],['Photos','18','Ready'],['Reports','7','Pending'],['Exports','24','Complete']]
AFTER=[row[:] for row in BEFORE]
AFTER[2][2]='Checked in native X11'

def setup(state):
    models.mkdir(parents=True,exist_ok=True)
    names=['eng.traineddata','chi_sim.traineddata']
    if state=='missing':
        if any((models/n).exists() for n in names):
            raise RuntimeError('Start with genuinely missing models')
    else:
        for n in names:shutil.copyfile(verified/n,models/n)
        if state=='corrupt':
            with (models/names[0]).open('r+b') as f:
                f.seek(19)
                old=f.read(1)
                f.seek(19);f.write(bytes([old[0]^1]))
            assert hashlib.sha256((models/names[0]).read_bytes()).digest()!=hashlib.sha256((verified/names[0]).read_bytes()).digest()
    return {n:hashlib.sha256((models/n).read_bytes()).hexdigest() for n in names if (models/n).exists()}

def check_state(state):
    start=time.monotonic()
    shas=setup(state)
    with open(img_path,'rb') as inp,tempfile.TemporaryFile() as stdout,tempfile.TemporaryFile() as stderr:
        p=subprocess.Popen(['/usr/bin/python3','-I','-B',str(worker),'--models',str(models),'--mode','grid','--language','eng'],stdin=inp,stdout=stdout,stderr=stderr)
        # wait4 includes worker process metrics. It is not summed subprocess memory.
        _,code,usage=os.wait4(p.pid,0)
        p.returncode=os.waitstatus_to_exitcode(code)
        stdout.seek(0); receipt=json.load(stdout)
        stderr.seek(0); diagnostic=stderr.read().decode('utf8','replace')
        assert p.returncode==0,(p.returncode,diagnostic)
        if state=='valid':
            assert receipt['state']=='review' and receipt['rows']==BEFORE,receipt
        else:
            assert receipt['state']=='unavailable' and receipt.get('reason')=={
                'missing':'models_or_engine_missing','corrupt':'offline_run_failed'}[state],receipt
        print(json.dumps({'state':state,'models_sha256':shas,'wall_ms_including_setup':round((time.monotonic()-start)*1000,2),
                          'worker_wait4_peak_rss_kib':usage.ru_maxrss,'receipt':receipt},ensure_ascii=False),flush=True)

def files():
    for name,tables in [('Image-only',[]),('Reviewed-native',[AFTER])]:
        p=out/(name+'.docx')
        assert p.stat().st_mode&0o777==0o600
        with ZipFile(p) as z:
            a=E.fromstring(z.read('word/document.xml'))
            assert len(list(a.iter(W+'drawing')))==1
            actual=[[[ ''.join(t.text or '' for t in cell.iter(W+'t')) for cell in row.findall(W+'tc')]
                    for row in table.findall(W+'tr')] for table in a.iter(W+'tbl')]
            assert actual==tables,actual
            media=[n for n in z.namelist() if n.startswith('word/media/')]
            assert len(media)==1
            with Image.open(io.BytesIO(z.read(media[0]))) as x,Image.open(img_path) as y:
                assert x.size==y.size and x.tobytes()==y.tobytes()
        print(name,'valid media + expected Word structure')
    with ZipFile(out/'Reviewed-native.odt') as z:
        a=E.fromstring(z.read('content.xml'))
        assert len(list(a.iter(D+'image')))==1
        tabs=list(a.iter(T+'table'));assert len(tabs)==1
        rows=[[''.join(c.itertext()) for c in row.findall(T+'table-cell')] for row in tabs[0].iter(T+'table-row')]
        assert rows==AFTER,rows
    print('Writer: exactly 12 editable cells in order and approved edited value')

if __name__=='__main__':
    if sys.argv[1]=='files':files()
    else:check_state(sys.argv[1])
