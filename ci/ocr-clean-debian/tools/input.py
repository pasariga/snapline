from ctypes import CDLL,c_void_p,c_char_p,c_uint,c_ulong,c_int
import sys,time
x=CDLL('libX11.so.6'); t=CDLL('libXtst.so.6')
x.XOpenDisplay.argtypes=[c_char_p]; x.XOpenDisplay.restype=c_void_p
x.XStringToKeysym.argtypes=[c_char_p]; x.XStringToKeysym.restype=c_ulong
x.XKeysymToKeycode.argtypes=[c_void_p,c_ulong]; x.XKeysymToKeycode.restype=c_uint
x.XSetInputFocus.argtypes=[c_void_p,c_ulong,c_int,c_ulong]
x.XFlush.argtypes=[c_void_p]; x.XSync.argtypes=[c_void_p,c_int]
t.XTestFakeMotionEvent.argtypes=[c_void_p,c_int,c_int,c_int,c_ulong]
t.XTestFakeButtonEvent.argtypes=[c_void_p,c_uint,c_int,c_ulong]
t.XTestFakeKeyEvent.argtypes=[c_void_p,c_uint,c_int,c_ulong]
d=x.XOpenDisplay(None)
if not d: raise RuntimeError('No X display')
def sync(): x.XSync(d,0); time.sleep(.10)
def key(name,state):
 code=x.XKeysymToKeycode(d,x.XStringToKeysym(name.encode()))
 if not code: raise ValueError(name)
 t.XTestFakeKeyEvent(d,code,state,0)
def click(px,py):
 t.XTestFakeMotionEvent(d,0,px,py,0);sync()
 t.XTestFakeButtonEvent(d,1,1,0); t.XTestFakeButtonEvent(d,1,0,0);sync()
for arg in sys.argv[1:]:
 if arg.startswith('focus:'): x.XSetInputFocus(d,int(arg[6:],0),1,0);sync()
 elif arg.startswith('text:'):
  for ch in arg[5:]:
   fnames={' ':'space','-':'minus','.':'period','/':'slash','_':'underscore'}
   name=fnames.get(ch,ch.lower())
   shift=ch.isupper() or ch=='_'
   if shift: key('Shift_L',1)
   key(name,1);key(name,0)
   if shift: key('Shift_L',0)
  sync()
 elif ',' in arg: click(*map(int,arg.split(',')))
 else:
  keys=arg.split('+')
  for k in keys: key(k,1)
  for k in reversed(keys): key(k,0)
  sync()
