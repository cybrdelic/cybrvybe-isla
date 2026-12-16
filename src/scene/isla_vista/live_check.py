"""Isolated test of actual Studio frames, coalescing, bad writes and reuse."""
import uuid
from studio_queue import reserve,GPU
import subprocess as sp,time,shutil,os,re,json,tempfile
from pathlib import Path
from PIL import Image
root=Path(__file__).resolve().parents[3]
exe=root/'build-fast/cybrvybe_studio.exe'
lab=root/'renders/6570'
os.environ['CYBRVYBE_AGENT_SESSION']=uuid.uuid4().hex
def command(*args,cwd=root):
 return sp.run([exe,*args],cwd=cwd,timeout=15).returncode
os.environ['CYBRVYBE_LIVE_CHECK']='1'
if command('--isla-status')!=3:raise SystemExit('Existing live test left alone')
source=lab/'growth/assets/isla_vista'
def wait(test,seconds=55):
 deadline=time.monotonic()+seconds
 while time.monotonic()<deadline:
  if test():return
  if proc.poll()!=None:raise RuntimeError('Exited '+str(proc.returncode))
  time.sleep(.2)
 raise TimeoutError(log()[-320:])
def stamp():return shot.stat().st_mtime_ns if shot.exists() else 0
def capture(tag):
 old=stamp()
 assert command('--isla-capture')==0
 wait(lambda:stamp()!=old)
 time.sleep(.4)
 with Image.open(shot) as im:
  assert im.size==(960,540)
  im.convert('RGB').save(lab/('reload-'+tag+'.jpg'),quality=90)
def log():return record.read_text(errors='replace') if record.exists()else ''
with reserve(root/'build-fast',[GPU]),tempfile.TemporaryDirectory(dir=lab,prefix='watch-test-') as sandbox:
 folder=Path(sandbox);shot=folder/'agent-capture.png';assets=folder/'assets/isla_vista';assets.mkdir(parents=True)
 for f in ['block.gltf','cameras.txt','interior.txt']:shutil.copy2(source/f,assets/f)
 # These resources are immutable for this test. Write only to isolated copies.
 for f in ['block.bin','block.gltf.authored.aether']:os.link(source/f,assets/f)
 shutil.copytree(source/'maps',assets/'maps',copy_function=os.link)
 record=folder/'cybrvybe_engine.log'
 proc=sp.Popen([exe,'--scene','isla-vista','--cam-preset','29','--width','960','--height','540','--realtime','--dlss','rr','--no-dlss-fg','--exit-after-frames','2000'],cwd=folder)
 try:
  wait(lambda:'Watching' in log())
  capture('before')
  marker=assets/'.publishing';marker.touch()
  cameras=assets/'cameras.txt';data=cameras.read_bytes()
  cameras.write_bytes(b'incomplete')
  time.sleep(2)
  assert 'Rejected incomplete' not in log()
  marker.unlink()
  wait(lambda:'Rejected incomplete' in log())
  cameras.write_bytes(data)
  for _ in range(4):time.sleep(.12);cameras.touch()
  wait(lambda:'Updated ' in log() and '[Live] Updated' in log())
  capture('after')
  # The alternate launch must be handed off without creating a second renderer.
  assert command('--scene','isla-vista',cwd=lab/'growth')==0
  wait(lambda:'Reused Studio window' in log())
  wait(lambda:log().count('[Live] Updated')>=2)
  assert command('--scene','isla-vista',cwd=lab/'growth')==0
  wait(lambda:log().count('Reused Studio window')>=2)
  capture('reused')
  text=log()
  poses=re.findall(r'Captured current view at ([^\r\n]+)',text)
  assert len(poses)==3 and len(set(poses))==1,poses
  assert text.count('[Live] Updated')==2 and text.count('Rejected incomplete')==1
  assert proc.wait(timeout=130)==0
  print('Verified automatic reload, rejected partial scene, two reuses and three matching poses',poses[0])
 finally:
  if record.exists():shutil.copy2(record,lab/'reload-test.log')
  if proc.poll() is None:proc.terminate();proc.wait(timeout=15)
