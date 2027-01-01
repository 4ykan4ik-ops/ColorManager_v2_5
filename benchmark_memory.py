import os,sys,time,tempfile,json,resource,psutil,tkinter as tk
sys.path.insert(0,sys.argv[1]); from app import Manager; from core import Part
n=int(sys.argv[2]); proc=psutil.Process(); out={'n':n}; errors=[]
def rss(): return round(proc.memory_info().rss/1048576,2)
def stage(k,fn):
 t=time.perf_counter(); fn(); root.update(); out[k+'_ms']=round((time.perf_counter()-t)*1000,1);out[k+'_rss']=rss()
with tempfile.TemporaryDirectory() as tmp:
 os.environ['APPDATA']=tmp; root=tk.Tk(); root.report_callback_exception=lambda *e:errors.append(str(e[1])); m=Manager(root);root.update();m.cancel_pattern();stage('pattern',m.resize_pattern)
 def load():
  m.rows=[Part((i,),f'Деталь {i}',file=f'C:/Parts/part{i}.m3d',marking=f'AB.{i:06d}',color=(i*7919)&0xffffff) for i in range(n)]; m.preview()
 stage('load',load)
 def resize():
  for g in ('1920x1080','2560x1440','1500x920','2560x1440','1500x920'):
   root.geometry(g); root.update_idletasks();m.cancel_pattern();m.resize_pattern();root.update()
 stage('resize',resize)
 def scroll():
  for i in range(20):m.tree.yview_moveto(i/20);root.update()
 stage('scroll',scroll)
 def sel():
  m.tree.yview_moveto(0);root.update()
  for i in range(20):m.tree.selection_set(str(i+1));root.update()
 stage('select',sel)
 stage('shuffle',m.shuffle)
 def logs():
  for i in range(3000): m.addlog(f'OK {i}: '+('пример записи обработки компонента. '*15))
 stage('logs',logs)
 out['peak']=round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,2);out['errors']=errors;print(json.dumps(out),flush=True);m.close()
