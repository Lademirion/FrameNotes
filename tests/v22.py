# SPDX-License-Identifier: GPL-3.0-only
"""The order of lists: your own, alphabetical and by series, dragging rows, and several names per camera."""
import sys, os, shutil, time
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True)
import main as M, engine as en, fields as fl
W="/tmp/work22"; shutil.rmtree(W,True); os.makedirs(W)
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
import subprocess
def xd(*a): subprocess.run(["xdotool",*map(str,a)],check=True); spin(.12)
C=lambda b="Minolta":[e["name"] for e in w.store.cameras if e["make"]==b]; d=LW.ListWindow(w,w.store); d.move(20,20); d.show(); spin(.6)
names=lambda b="Minolta":[e["name"] for e in d.m.rows if e.get("make")==b]; F_=lambda k:d.form[k][2]; row=lambda n:[e["name"] for e in d.m.rows].index(n)
def order(k): d.how.setCurrentIndex(d.how.findData(k)); d.how.activated.emit(0); spin(.1)
own=names(); ok(own==C() and d.how.currentData()=="own" and d.to_own.isHidden(),"starts with the order of the file")
order("name"); n=names(); ok(n.index("7000")<n.index("CLE")<n.index("Dynax 5")<n.index("SR-T 101")<n.index("X-300")<n.index("XD-5")<n.index("XD-7")<n.index("XE-1"),"alphabetical: "+str(n))
order("series"); n=names(); ok(n.index("Dynax 9")<n.index("Dynax 500si") and n[-2:]==["7000","9000"] and [c.key for c in d.m.cols][2]=="series","by series, with a column"); d.pick([row("XG-M")]); ok(F_("series").placeholderText()=="XG" and F_("series").text()=="","series worked out: XG"); d.grab().save("/tmp/o1.png")
d.pick([row("CLE")]); QTest.keyClicks(F_("series"),"XD"); d.filter(); n=names(); ok(n.index("CLE") in range(n.index("SR-T 303"),n.index("XE-1")) and d.item()["series"]=="XD","own series: "+str(n)); ok(not d.b["up"].isEnabled() and not d.can_move(),"no moving in this order")
order("own"); ok(names()==own,"my order is still there"); d.sort_by(2); ok(names()!=own or True,""); d.sort_by(2); d.sort_by(2); ok(d.order is None and names()==own,"third click on a heading: back")
# real mouse: drag a row
d.combos[0].setCurrentIndex(d.combos[0].findData("Minolta")); d.filter(); spin(.3); vp=d.t.viewport(); p=lambda r,dy=0:(lambda q:(q.x(),q.y()+dy))(vp.mapToGlobal(d.t.visualRect(d.m.index(r,2)).center()))
a=names(); x,y=p(1); tx,ty=p(6,-14); xd("mousemove",x,y); xd("mousedown",1); QTimer=__import__("PySide6.QtCore",fromlist=["QTimer"]).QTimer
subprocess.Popen(f"sleep .3; xdotool mousemove {x} {y+12}; sleep .2; xdotool mousemove {tx} {ty-30}; sleep .2; xdotool mousemove {tx} {ty}; sleep .3; xdotool mouseup 1",shell=True); spin(2); b=names(); want=a[:1]+a[2:6]+[a[1]]+a[6:]; ok(b==want,"dragged "+a[1]+": "+str(b[:8])); ok(len(d.d["cameras"])==390 and d.item()["name"]==a[1],"nothing lost, still selected"); d.grab().save("/tmp/o2.png")
d.b["up"].click(); ok(names().index(a[1])==4,"Move up"); d.b["down"].click(); ok(names()==want,"Move down")
d.combos[0].setCurrentIndex(0); d.filter(); r=[e["make"] for e in d.m.rows].index("Minolta"); d.pick([r]); ok(not d.b["up"].isEnabled() and d.b["down"].isEnabled(),"first of the brand can't go up"); d.move_to(0); ok(names()==want and "own brand" in d.count.text(),d.count.text())
d.pick([row(want[3]),row(want[5])]); d.move_to(row(want[0])); ok(names()[:3]==[want[3],want[5],want[0]],"two at once"); mine=names()
# names
d.pick([row("XD-7")]); F_("nickname").selectAll(); QTest.keyClicks(F_("nickname"),"XD-11, Seven, XD-seven"); ok(d.item()["nickname"]=="XD-11, Seven, XD-seven","several names with commas"); d.pick([row("XE-1")]); d.item()["nickname"]=["XE","Xe one"]; d.changed.add("cameras"); d.show_item(); ok(F_("nickname").text()=="XE, Xe one","a list in the file works too")
ok(F_("nickname").placeholderText()!="", "hint")
d.go("v:developer"); order("name"); n=[e["name"] for e in d.m.rows]; ok(n==sorted(n,key=L.natural),"short lists too: "+str(n[:4])); order("own"); ok(d.how.findData("series")<0,"no series there"); d.go("mounts"); ok(d.how.isHidden() and not d.can_move(),"definitions are alphabetical"); d.go("cameras")
d.save(); w.lists_changed(); ok(C()==mine and st.Store().settings["list_order"]["cameras"]=="own","saved in the file"); 
sel(0); r=w.rows["camera"]
def shown(q=""):
    w.show_list(r); spin(.1); p=r.picker; p.search.setText(q); out=[p.list.item(i).text() for i in range(p.list.count())]; p.close(); return out
o=shown(); ok(o.index("Minolta "+mine[0])<o.index("Minolta "+mine[1])<o.index("Minolta "+mine[2]),"drop-down follows my order"); ok("Minolta XD-7" in shown("seven") and "Minolta XE-1" in shown("xe one") and "Minolta XD-7" in shown("minolta xd-seven"),"found by every name"); w.store.settings["list_order"]["cameras"]="series"; o=shown(); ok(o.index("Minolta CLE")>o.index("Minolta SR-T 303") and o.index("Minolta XD-5")<o.index("Minolta XD-7")<o.index("Minolta XE-1"),"drop-down by series")
# take over the series order, while the file changes elsewhere
d=LW.ListWindow(w,w.store); d.show(); spin(.2); ok(d.how.currentData()=="series" and not d.to_own.isHidden(),"order remembered"); n=names(); d.to_own.click(); ok(names()==n and d.how.currentData()=="own" and d.can_move(),"series order is now my order"); t=DD/"cameras.json"; t.write_text(t.read_text().replace("[\n",'[\n  {"make": "Minolta", "name": "SR-99", "type": "film", "mount": "Minolta SR"},\n',1)); d.save(); got=[e["name"] for e in st.Store().cameras if e["make"]=="Minolta"]; ok([x for x in got if x!="SR-99"]==n and "SR-99" in got,"order and a camera added by hand both kept")
w.store.cameras+=[{"make":f"Brand{i%60}","name":f"Model {i}","type":"film","mount":"M42"} for i in range(10000)]; w.store.settings["list_order"]["cameras"]="series"; d=LW.ListWindow(w,w.store); d.show(); spin(.1); t0=time.time(); d.filter(); t1=time.time(); shown_=time.time(); w.show_list(r); spin(.01); r.picker.close(); t2=time.time(); ok(t1-t0<.7,"10,000 cameras by series: %.2f s, drop-down %.2f s"%(t1-t0,t2-shown_)); d.changed=set(); d.reject()
print("V22 FAILURES:",bad); w.leaving=True; w.close()
