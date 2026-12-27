# SPDX-License-Identifier: GPL-3.0-only
"""Memory: only nearby thumbnails are kept, and closed photos are let go."""
import sys, os, shutil, time
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True)
import main as M, engine as en, fields as fl
W="/tmp/work23"; shutil.rmtree(W,True); os.makedirs(W)
for i in range(1,7): shutil.copy(f"/tmp/samples/Roll12_0{i}.jpg",W)
et=en.ExifTool(); P=[f"{W}/Roll12_0{i}.jpg" for i in range(1,7)]
et.run(["-overwrite_original","-Make=SONY","-Model=DSLR-A500","-LensModel=DT 30mm F2.8 SAM","-FocalLength=30","-ISO=100","-FNumber=8","-ExposureTime=1/60","-DateTimeOriginal=2026:01:24 14:30:00","-ExposureCompensation=1","-FocalLengthIn35mmFormat=45","-MaxApertureValue=2.8",*P[:3]]); et.run(["-overwrite_original","-Make=SONY","-Model=XYZ-9",P[3]]); et.run(["-overwrite_original","-Make=Nikon","-Model=F2","-LensModel=Nikkor 50mm",P[4]]); et.close()
sys.argv=["x"]; app,w=M.start(); w.resize(1440,900); S=w.store.settings; bad=0; S["preview_before_writing"]=False
def spin(s=.3):
    t=time.time()+s
    while time.time()<t: app.processEvents(); time.sleep(.005)
def ok(c,m):
    global bad
    bad+=not c; print("ok  " if c else "FAIL",m)
def sel(*n): m=w.grid.selectionModel(); m.clearSelection(); [m.select(w.model.index(i),M.QItemSelectionModel.Select) for i in n]; spin(.15)
g=lambda i,*k:[fl.read(fl.BY_ID[x],w.et.read([P[i]])[P[i]]) for x in k]; K=("camera","lens","scanner","scan_lens")
import json, store as st, lists as L
from pathlib import Path
from PySide6.QtCore import Qt, QEvent, QPointF; from PySide6.QtGui import QKeyEvent, QMouseEvent
class QTest:
    def keyClicks(x,t):
        x=x.lineEdit() if hasattr(x,"lineEdit") and x.lineEdit() else x
        for ch in t: [app.sendEvent(x,QKeyEvent(k,0,Qt.NoModifier,ch)) for k in (QEvent.KeyPress,QEvent.KeyRelease)]
    def keyClick(x,key): [app.sendEvent(x,QKeyEvent(k,key,Qt.NoModifier,"\r")) for k in (QEvent.KeyPress,QEvent.KeyRelease)]
    def mouseClick(x,b,pos): [app.sendEvent(x,QMouseEvent(k,QPointF(pos),QPointF(x.mapToGlobal(pos)),b,b if k==QEvent.MouseButtonPress else Qt.NoButton,Qt.NoModifier)) for k in (QEvent.MouseButtonPress,QEvent.MouseButtonRelease)]
import dialogs as D, listwindow as LW
DD=Path(R+"/data"); w.open_folder(W); spin(1.5); R_=w.rows
import gc, thumbs, viewer as V
from PySide6.QtWidgets import QDialog
B="/tmp/framenotes-test/many"; shutil.rmtree(B,True); os.makedirs(B)
for i in range(600): shutil.copy(P[i%6],f"{B}/IMG_{i:04}.jpg")
thumbs.vips().Image.black(200,120,bands=3).copy(interpretation="srgb").jpegsave(B+"/IMG_0000a tiny.jpg")
idle=lambda: w.thumbs.pool.activeThreadCount()==0 and not w.thumbs.asked
def until(f,m=60):
    t=time.time()
    while not f() and time.time()-t<m: spin(.02)
    return f()
mo=w.model; big=lambda f:(lambda p:max(p.width(),p.height()) if p else 0)(mo.pix.get(f)); seen=lambda:[mo.files[i] for i in range(len(mo.files)) if w.grid.visualRect(mo.index(i,0)).intersects(w.grid.viewport().rect())]; allin=lambda:all(f in mo.pix for f in seen())
w.set_zoom(100); w.open_folder(B); spin(.3); until(lambda:len(w.meta)==601 and idle()); ok(mo.half and allin() and all(big(f)<=260 for f in seen()),"small thumbnails at 100 percent, %d on screen"%len(seen()))
b=w.grid.verticalScrollBar()
for y in range(0,b.maximum()+1,400): b.setValue(y); spin(.02)
b.setValue(b.maximum()); ok(until(lambda:idle() and allin()),"the end of the list is there after fast scrolling"); ok(len(mo.pix)<=max(120,3*mo.on_screen),"%d of 601 in memory"%len(mo.pix)); n0=w.thumbs.n; spin(.6); ok(w.thumbs.n==n0,"nothing is loaded over and over")
b.setValue(0); ok(until(lambda:idle() and allin()),"scrolled back: loaded again from the cache"); w.set_zoom(250); spin(.3); ok(until(lambda:idle() and all(f not in mo.small for f in seen())) and all(big(f)==520 for f in seen() if "tiny" not in f),"sharp when zoomed in: "+str([big(f) for f in seen()][:4])); n0=w.thumbs.n; w.grid.viewport().update(); spin(.5); ok(w.thumbs.n==n0,"a tiny photo isn't loaded over and over"); w.set_zoom(50); spin(.3); until(idle); ok(all(big(f)<=260 for f in mo.pix) and allin(),"small again, %d on screen, %d in memory"%(len(seen()),len(mo.pix)))
w.set_zoom(100); spin(.3); sel(1); w.rows["notes"].put("x"); ok(w.apply() and until(lambda:idle() and allin()),"after writing, all thumbnails are there"); n1=big(mo.files[2]); ok(n1>0,"")
real=V.Viewer.exec; left=[]
def ex(v): v.show(); until(lambda:v.ready); left.append(v.cv.imgs[0].width()); v.accept(); return 1
M.Viewer.exec=ex; k=len(w.findChildren(V.Viewer)); [w.view(i) for i in (1,2,3)]; spin(.4); app.sendPostedEvents(None,__import__("PySide6.QtCore",fromlist=["QEvent"]).QEvent.DeferredDelete); ok(left and len(w.findChildren(V.Viewer))==k==0,"closed views are gone: "+str(left))
import json
v=thumbs.vips(); im=v.Image.xyz(3001,2001).extract_band(0).linear(255/3001,0).cast("uchar"); im=im.bandjoin([im,im]).copy(interpretation="srgb"); im.tiffsave("/tmp/framenotes-test/ramp.tif"); q,s=thumbs.levels("/tmp/framenotes-test/ramp.tif"); gc.collect(); ok(s==1 and [x.width() for x in q]==[3001,1501,751][:len(q)] or [x.width() for x in q][0]==3001,"sizes "+str([x.width() for x in q])); ok(all(abs(x.pixelColor(x.width()*3//4,x.height()//2).red()-191)<3 for x in q),"right pixels in every size")
print("V23 FAILURES:",bad); w.leaving=True; w.close()
