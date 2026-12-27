# SPDX-License-Identifier: GPL-3.0-only
"""Real X11 mouse and keyboard (xdotool), as a person would use it."""
import sys, os, shutil, time, subprocess
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True); shutil.copytree(R+"/program/app/defaults",R+"/data")
import main as M
from PySide6.QtCore import QPoint
W="/tmp/work2"; shutil.rmtree(W,True); shutil.copytree("/tmp/samples",W); os.remove(W+"/broken.jpg")
sys.argv=["x",W]; app,w=M.start(); w.move(20,20); bad=0
def spin(s=.4):
    t=time.time()+s
    while time.time()<t: app.processEvents(); time.sleep(.005)
def xd(*a): subprocess.run(["xdotool",*map(str,a)],check=True); spin(.35)
def ok(c,m):
    global bad
    bad+=not c; print("ok  " if c else "FAIL",m)
def at(i,dx=0,dy=0): r=w.grid.visualRect(w.model.index(i)).center(); g=w.grid.viewport().mapToGlobal(r+QPoint(dx,dy)); return g.x(),g.y()
def sel(): return sorted(i.row() for i in w.grid.selectionModel().selectedIndexes())
spin(2.5)
xd("mousemove",*at(0),"click",1); ok(sel()==[0],f"click selects {sel()}")
xd("keydown","ctrl","mousemove",*at(2),"click",1,"keyup","ctrl"); ok(sel()==[0,2],f"ctrl+click adds {sel()}")
xd("mousemove",*at(0),"click",1); xd("keydown","shift","mousemove",*at(3),"click",1,"keyup","shift"); ok(sel()==[0,1,2,3],f"shift+click range {sel()}")
xd("key","ctrl+a"); ok(len(sel())==15,f"ctrl+a {len(sel())}")
xd("mousemove",*at(0),"click",1); xd("key","Right"); ok(sel()==[1],f"arrow key {sel()}")
r0=w.grid.visualRect(w.model.index(0)); r1=w.grid.visualRect(w.model.index(1)); vp=w.grid.viewport(); a=vp.mapToGlobal(r0.topLeft()+QPoint(4,4)); b=vp.mapToGlobal(r1.center())
xd("mousemove",a.x(),a.y(),"mousedown",1); xd("mousemove",(a.x()+b.x())//2,(a.y()+b.y())//2); xd("mousemove",b.x(),b.y()); xd("mouseup",1); ok(sel()==[0,1],f"drag a box {sel()}")
v=w.grid.verticalScrollBar(); s=v.value(); xd("mousemove",*at(1),"click",5); ok(v.value()>s,"wheel scrolls"); s=v.value(); g=vp.mapToGlobal(vp.rect().center()); x,y=g.x(),g.y(); v.setValue(0); s=0; spin(); xd("mousemove",x,y,"mousedown",2); xd("mousemove",x,y-120); xd("mouseup",2); ok(v.value()>s,"middle-drag scrolls"); v.setValue(0); spin()
z=w.tile.zoom; xd("keydown","ctrl","mousemove",*at(1),"click",4,"keyup","ctrl"); ok(w.tile.zoom>z,"ctrl+wheel zooms"); w.set_zoom(100); spin()
def c(o): g=o.mapToGlobal(o.rect().center()); return g.x(),g.y()
xd("mousemove",*at(1),"click",1); w.rows["camera"].btn; xd("mousemove",*c(w.rows["iso"].edit),"click",1); xd("type","400"); ok(w.rows["iso"].value=="400","type into a field")
xd("mousemove",*c(w.rows["camera"].btn),"click",1); xd("type","nikon f3"); xd("key","Return"); ok(w.rows["camera"].value=="Nikon F3",f"pick from the list with keys {w.rows['camera'].value}")
xd("mousemove",*c(w.rows["film"].btn),"click",1); p=w.rows["film"].picker; it=p.list.visualItemRect(p.list.item(2)); g=p.list.viewport().mapToGlobal(QPoint(40,it.center().y())); t=p.list.item(2).text(); xd("mousemove",g.x(),g.y(),"click",1); ok(w.rows["film"].value==t and not p.isVisible(),f"pick from the list with the mouse {w.rows['film'].value}")
xd("mousemove",*c(w.rows["camera"].toggle),"click",1); ok(not w.rows["camera"].pending,"toggle by mouse")
ok(sel()==[1],"photos stay selected meanwhile")
# after a drag that begins inside a selected photo
print("MOUSE FAILURES:",bad); w.leaving=True; w.close()
