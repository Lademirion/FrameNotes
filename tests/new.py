# SPDX-License-Identifier: GPL-3.0-only
"""Real mouse: double-click, hover, viewer. Plus themes, system colours and existing camera data."""
import sys, os, shutil, time, subprocess, zipfile
from pathlib import Path
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True); shutil.copytree(R+"/program/app/defaults",R+"/data"); import json as js; os.makedirs(R+"/data",exist_ok=True); open(R+"/data/fields.json","w").write(js.dumps([{**e,"show":True} for e in js.load(open(R+"/program/app/defaults/fields.json"))]))      # every field, also the ones that start out hidden
import main as M, theme, viewer, dialogs as D, engine as en, fields as fl, store as st
from PySide6.QtCore import QPoint, QTimer, Qt
W="/tmp/work3"; shutil.rmtree(W,True); shutil.copytree("/tmp/samples",W); os.remove(W+"/broken.jpg")
et=en.ExifTool(); E="-overwrite_original"
# the way cameras really write their data
et.run([E,"-Make=NIKON CORPORATION","-Model=NIKON Z 6","-LensModel=NIKKOR Z 50mm f/1.8 S","-ISO=200","-FNumber=2.8","-ExposureTime=1/250","-DateTimeOriginal=2024:05:06 07:08:09","-OffsetTimeOriginal=+02:00","-FocalLength=50","-FocalLengthIn35mmFormat=50","-ExposureProgram=Aperture-priority AE","-MeteringMode=Multi-segment","-Flash=No Flash","-Orientation#=6","-Artist=G P","-GPSLatitude=57.6348","-GPSLatitudeRef=N","-GPSLongitude=18.2948","-GPSLongitudeRef=E",W+"/Roll12_01.jpg"])
et.run([E,"-Make=Canon","-Model=Canon EOS R6m2","-LensModel=RF50mm F1.8 STM","-ISO=6400","-FNumber=1.8","-ExposureTime=1/60",W+"/Roll12_02.jpg"]); et.run([E,"-XMP-tiff:Make=SONY","-XMP-tiff:Model=ILCE-7M4","-XMP-exif:FNumber=4","-XMP-aux:Lens=FE 50mm F1.8",W+"/scan 16bit.tif"]); et.close()
sys.argv=["x",W]; app,w=M.start(); w.move(20,20); w.resize(1400,880); bad=0
def spin(s=.4):
    t=time.time()+s
    while time.time()<t: app.processEvents(); time.sleep(.005)
def ok(c,m):
    global bad
    bad+=not c; print("ok  " if c else "FAIL",m)
def xd(*a): subprocess.run(["xdotool",*map(str,a)],check=True)
def at(i,dx=0): r=w.grid.visualRect(w.model.index(i)).center(); g=w.grid.viewport().mapToGlobal(r+QPoint(dx,0)); return g.x(),g.y()
def sel(): return sorted(i.row() for i in w.grid.selectionModel().selectedIndexes())
def rows(): return {k:r.text() for k,r in w.rows.items() if r.toggle.isChecked()}
spin(2.5); xd("mousemove",*at(0),"click",1); spin(.6); v=rows(); print(v)
ok(all(v.get(k)==x for k,x in dict(camera="NIKON Z 6",lens="NIKKOR Z 50mm f/1.8 S",iso="200",aperture="f/2.8",shutter="1/250",date="2024-05-06 07:08:09",focal="50",program="Aperture-priority AE",photographer="G P",gps="57.634800, 18.294800").items()),"existing camera data is switched on and filled in"); ok(not w.pending(),"and doesn't count as a change")
xd("mousemove",*at(1),"click",1); spin(.6); ok(rows().get("camera")=="Canon EOS R6m2" and rows().get("aperture")=="f/1.8","second camera"); w.grid.clearSelection(); w.grid.selectionModel().select(w.model.index(w.model.row[W+"/scan 16bit.tif"]),M.QItemSelectionModel.Select); spin(); ok(rows().get("camera")=="SONY ILCE-7M4" and rows().get("lens")=="FE 50mm F1.8","data that is only in XMP: "+str(rows()))
# double-click keeps the selection
def closing(fn,ms=900):
    def go():
        d=app.activeModalWidget(); fn(d)
    QTimer.singleShot(ms,go)
xd("mousemove",*at(0),"click",1); spin(.7); xd("keydown","ctrl"); xd("mousemove",*at(2),"click",1); xd("mousemove",*at(3),"click",1); xd("keyup","ctrl"); spin(.7); ok(sel()==[0,2,3],sel())
seen=[]
def look(d): seen.append((type(d).__name__,d.windowTitle(),d.ready,sel(),d.cv.imgs[0].width() if d.cv.imgs else 0,d.cv.imgs[0].height() if d.cv.imgs else 0,list(d.cv.text))); d.grab().save("/tmp/view.png"); d.accept()
closing(look,1600); xd("mousemove",*at(2),"click","--repeat",2,"--delay",60,1); spin(2.4); ok(seen and seen[-1][1]=="Roll12_03.jpg" and seen[-1][2] and sel()==[0,2,3],f"double-click on a selected photo: {seen[-1:]} selection after {sel()}")
closing(look,1600); xd("mousemove",*at(4),"click","--repeat",2,"--delay",60,1); spin(2.4); ok(len(seen)==2 and seen[-1][1]=="Roll12_05.jpg" and sel()==[0,2,3],f"double-click on another photo keeps the selection: {sel()}")
xd("mousemove",*at(1),"click",1); spin(.8); ok(sel()==[1],"a single click still selects one")
# viewer: rotation, info, keys, zoom
def drive(d):
    a=d.cv.imgs[0]; ok((a.width(),a.height())==(800,1200),f"turned the right way up {a.width()}x{a.height()}"); ok(d.cv.text==["NIKON Z 6","NIKKOR Z 50mm f/1.8 S","50 mm    f/2.8    1/250 s    ISO 200","2024-05-06 07:08:09"],d.cv.text); d.grab().save("/tmp/view2.png")
    xd("key","Right"); spin(.8); ok(d.windowTitle()=="Roll12_02.jpg","arrow key: next photo"); xd("key","1"); spin(.3); ok(abs(d.cv.z-1)<.01,"1 = 100%"); c=d.cv.mapToGlobal(d.cv.rect().center()); xd("mousemove",c.x(),c.y(),"click",4,"click",4); spin(.3); ok(d.cv.z>1.5,"wheel zooms in"); x=d.cv.c.x(); xd("mousedown",1); xd("mousemove",c.x()-150,c.y()); xd("mouseup",1); spin(.3); ok(d.cv.c.x()>x,"drag moves the picture"); xd("key","0"); spin(.2); ok(d.cv.fit,"0 = fit"); t=len(d.cv.text); xd("key","i"); spin(.2); ok(t and not d.cv.text,"I hides the data"); xd("key","i"); xd("key","Escape"); spin(.3)
xd("mousemove",*at(0),"click",1); spin(.8); closing(drive,1500); xd("key","Return"); spin(4.5); ok(app.activeModalWidget() is None and sel()==[0],"Enter opens, Esc closes")
# hover
c=w.path.mapToGlobal(QPoint(20,5)); xd("mousemove",c.x(),c.y()); spin(.3); xd("mousemove",*at(0)); spin(.25); ok(not w.hover.isVisible(),"no preview at once"); spin(1.2); ok(w.hover.isVisible() and w.hover.pix.width()>520*.6 and len(w.hover.text)==4,"hover shows a larger preview"); w.grab().save("/tmp/hover.png")
xd("mousemove",*at(0),"click",1); spin(.3); ok(not w.hover.isVisible() and sel()==[0],"clicking hides it and still selects"); xd("mousemove",*at(1)); spin(1); ok(w.hover.isVisible() and w.hover.path.endswith("02.jpg"),"next photo"); g=w.path.mapToGlobal(QPoint(20,5)); xd("mousemove",g.x(),g.y()); spin(.3); ok(not w.hover.isVisible(),"gone when the mouse leaves")
w.store.settings["hover_preview"]=False; xd("mousemove",*at(1)); spin(1); ok(not w.hover.isVisible(),"can be switched off"); w.store.settings["hover_preview"]=True
# themes
T=Path(R)/"themes"; tp=T/"tpl"; shutil.rmtree(tp,True); shutil.copytree(os.environ["FRAMENOTES_REPO"]+"/theme-template",tp)
s=w.store.settings; s["appearance"]="tpl"; w.restyle_all(); ok(theme.now["accent"]=="#1f6f8b" and theme.look["buttons"] and not theme.find("tpl").load().notes,"template loads with no warnings")
f=tp/"theme.toml"; f.write_text(f.read_text().replace('accent  = "#1f6f8b"','accent  = "#8b1f6f"')); spin(1.2); ok(theme.now["accent"]=="#8b1f6f","saving theme.toml updates the window straight away")
f.write_text(f.read_text().replace('fields = 6','fields = \n')); spin(1.2); n=theme.find("tpl").load().notes; ok("line" in n[0] and theme.now["accent"]==theme.LIGHT["accent"],n[0])
f.write_text('[colours]\nink="#aaaaaa"\nwindw="#111111"\nsurface="red"\n[images]\nempty="nope.png"\n[images.window]\nfile="../../data/films.json"\n[buttons]\nslice="big"\n'); n=theme.find("tpl").load().notes; print("   ","\n    ".join(n)); ok(len(n)>=6,"mistakes are explained"); shutil.rmtree(tp)
with zipfile.ZipFile(T/"evil.zip","w") as z: z.writestr("theme.toml",'[theme]\nname="x"'); z.writestr("../../../evil.png","x")
ok("unsafe" in theme.find("evil.zip").load().notes[0],"unsafe zip refused"); os.remove(T/"evil.zip"); (T/"bad.zip").write_bytes(b"no"); ok(theme.find("bad.zip").load().notes,"broken zip explained"); os.remove(T/"bad.zip")
s["appearance"]="Inari.zip"; w.restyle_all(); ok(theme.now["accent"]=="#ee7357" and theme.look["images"],"zip theme"); s["appearance"]="gone"; w.restyle_all(); ok(theme.now["name"] in("light","dark"),"missing theme falls back")
# KDE colours
C=Path("/tmp/kdecfg"); C.mkdir(exist_ok=True); (C/"kdeglobals").write_text("[General]\nColorScheme=Test\nAccentColor=230,45,120\n[Colors:Window]\nBackgroundNormal=32,35,38\nForegroundNormal=252,252,252\n[Colors:View]\nBackgroundNormal=20,22,24\n[Colors:Selection]\nBackgroundNormal=61,174,233\n")
os.environ.update(XDG_CONFIG_HOME=str(C),XDG_CURRENT_DESKTOP="KDE"); s["appearance"]="colours"; w.restyle_all(); spin(.2); ok(theme.now["window"]=="#202326" and theme.now["surface"]=="#141618" and theme.now["accent"]=="#e62d78" and theme.now["name"]=="dark","KDE colour scheme used"); w.grab().save("/tmp/kde.png"); os.environ["XDG_CURRENT_DESKTOP"]="X"; w.restyle_all(); print("    without KDE:",theme.now["accent"],theme.now["name"])
ok(st.DEFAULT_SETTINGS["appearance"]=="system","system colours are off from the start"); s["appearance"]="system"; w.restyle_all()
# settings and about
d=D.Settings(w,w.store,1); d.show(); spin(.2); d.look.setCurrentIndex(d.look.findData("Inari.zip")); d.try_look(); spin(.3); ok(theme.now["accent"]=="#ee7357","theme shows while choosing"); d.grab().save("/tmp/se1.png"); d.reject(); ok(theme.now["accent"]!="#ee7357","Cancel puts the old one back")
d=D.Settings(w,w.store,2); d.show(); spin(.2); d.grab().save("/tmp/se2.png"); [d.il.item(i).setCheckState(Qt.Checked) for i in range(d.il.count()) if d.il.item(i).text()=="Notes"]; d.save(); ok("notes" in s["info_fields"],"chosen data saved"); d=D.About(w,"13.69"); d.show(); spin(.2); d.grab().save("/tmp/about.png"); d.close()
print("NEW FAILURES:",bad); w.leaving=True; w.close()
