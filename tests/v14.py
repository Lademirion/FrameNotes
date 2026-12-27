# SPDX-License-Identifier: GPL-3.0-only
"""Version 1.4: saving again and again, locked files, descriptions, moving data."""
import sys, os, shutil, time, json, hashlib, stat
from pathlib import Path
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True); OLD=Path(R).parent/"FrameNotes old"; shutil.rmtree(OLD,True)
import main as M, dialogs as D, engine as en, fields as fl, store as st
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QPushButton
bad=0
def ok(c,m):
    global bad
    bad+=not c; print("ok  " if c else "FAIL",m)
W="/tmp/work14"; shutil.rmtree(W,True); shutil.copytree("/tmp/samples",W); os.remove(W+"/broken.jpg"); os.remove(W+"/notes.txt")
sys.argv=["x"]; app,w=M.start(); S=w.store.settings
def spin(s=.3):
    t=time.time()+s
    while time.time()<t: app.processEvents(); time.sleep(.005)
def later(fn,ms=300):
    def go():
        d=app.activeModalWidget()
        if d is None or isinstance(d,D.Progress): QTimer.singleShot(150,go); return
        fn(d)
    QTimer.singleShot(ms,go)
btn=lambda d,t: next(b for b in d.findChildren(QPushButton) if t in b.text())
def sel(*n):
    m=w.grid.selectionModel(); m.clearSelection(); [m.select(w.model.index(i),M.QItemSelectionModel.Select) for i in n]; spin(.15)
rd=lambda f:w.et.read([f])[f]; msgs=[]
ok((st.DATA/"values.json").exists() and (st.PRESETS/"file names.txt").exists(),"data folder is made at the first start")
w.open_folder(W); spin(2); S["preview_before_writing"]=False; M.say=lambda p,t,x,*a:msgs.append(f"{t}: {x}")
# --- description
os_=lambda f,*a:w.et.run(["-overwrite_original",*a,f]); f0=w.model.files[0]; os_(f0,"-EXIF:ImageDescription=SONY DSC"); w.open_folder(W); spin(1.5); sel(0); ok(w.rows["description"].text()=="SONY DSC","camera text is still shown")
w.rows["description"].put("Line one\nLine two"); w.apply(); m=rd(f0); ok(m.get("XMP-dc:Description")=="Line one\nLine two" and "EXIF:ImageDescription" not in m and "XMP-dc:Title" not in m,"description only in dc:description, not in Subject")
os_(f0,"-EXIF:ImageDescription=Gear: X","-XMP-dc:Description=Gear: X"); os_(w.model.files[1],"-EXIF:ImageDescription=Old text"); w.open_folder(W); spin(1.5); sel(0,1,2); w.move_descriptions(); ok(["EXIF:ImageDescription" in rd(f) for f in w.model.files[:3]]==[False]*3 and [rd(f).get("XMP-dc:Description") for f in w.model.files[:3]]==["Gear: X","Old text",None],"old photos can be moved over"); w.move_descriptions(); ok("None of these" in msgs[-1],msgs[-1])
S["title_from_name"]=True; sel(0,3); w.rows["iso"].put("200"); w.apply(); ok([rd(f).get("XMP-dc:Title") for f in (w.model.files[0],w.model.files[3])]==["Roll12_01","Roll12_04"],"file name as title"); S["rename_files"]=True; w.rows["date"].put("2026-01-24"); w.rows["film"].put("CineStill 400D"); w.apply(); n=w.selected(); ok([os.path.basename(x) for x in n]==["2026_01_24_01.jpg","2026_01_24_02.jpg"] and rd(n[0])["XMP-dc:Title"]=="2026_01_24_01",f"title follows the new name {[os.path.basename(x) for x in n]}"); w.rows["title"].put("Mine"); w.apply(); w.rows["iso"].put("400"); w.apply(); ok(rd(w.selected()[0])["XMP-dc:Title"]=="Mine","own title is left alone"); S["title_from_name"]=S["rename_files"]=False
# --- many times in a row, every format, never an error, picture untouched
msgs.clear(); w.grid.selectAll(); spin(.3); px={f:w.et.run(["-s3","-ImageDataHash",f]) for f in w.shown}
for i in range(12): w.rows["title"].put(f"T{i}"); w.rows["iso"].put(str(100+i)); r=w.apply(); r or print("   ",i,msgs[-1:])
ok(not msgs and all(fl.read(fl.BY_ID["title"],rd(f))=="T11" for f in w.shown),f"12 times in a row on {len(w.shown)} photos"); ok(all(px[f]==w.et.run(["-s3","-ImageDataHash",f]) for f in w.shown),"the pictures themselves are the same"); ok(not [x for x in os.listdir(W) if "framenotes" in x or "_tmp" in x],"nothing left behind"); ok(len([x for x in os.listdir(W+"/_originals") if not x.endswith(".json")])==len(w.shown),"one backup each")
# --- files that are held by another program, as Windows does it (simulated)
real=os.replace; st.WAITS=(.01,.02); count=[0]; fails=[1]
def held(a,b):
    if "~framenotes" in str(a) and count[0]<fails[0]: count[0]+=1; raise PermissionError(13,"Access is denied")
    return real(a,b)
os.replace=held; sel(0); w.rows["title"].put("Held a moment"); ok(w.apply() and rd(w.shown[0])["XMP-dc:Title"]=="Held a moment","held for a moment: tried again")
count[0]=0; fails[0]=10**9; w.rows["title"].put("Held all the time"); a=os.stat(w.shown[0]).st_ino; ok(w.apply() and rd(w.shown[0])["XMP-dc:Title"]=="Held all the time" and os.stat(w.shown[0]).st_ino==a,"can't be swapped: written into the open file"); ok(w.et.run(["-s3","-ImageDataHash",w.shown[0]])==px[w.shown[0]],"picture still the same")
import builtins; op=builtins.open
def noopen(p,m="r",*a,**k):
    if m=="r+b": raise PermissionError(13,"Access is denied")
    return op(p,m,*a,**k)
st.open=noopen; h=hashlib.md5(Path(w.shown[0]).read_bytes()).hexdigest(); w.rows["title"].put("Locked"); r=w.apply(); ok(r is False and "Another program" in msgs[-1] and hashlib.md5(Path(w.shown[0]).read_bytes()).hexdigest()==h and w.changes(),"completely locked: clear message, photo unchanged, edit kept: "+msgs[-1].replace("\n"," ")); del st.open; os.replace=real; ok(w.apply() and rd(w.shown[0])["XMP-dc:Title"]=="Locked","works after it is let go")
sel(2); os.chmod(w.shown[0],0o444); w.rows["title"].put("Read-only"); ok(w.apply() and rd(w.shown[0])["XMP-dc:Title"]=="Read-only" and not os.stat(w.shown[0]).st_mode&0o200,"read-only photo is written and stays read-only"); os.chmod(w.shown[0],0o644)
lg=en.write_text; en.write_text=lambda *a:(_ for _ in ()).throw(PermissionError(13,"x")); msgs.clear(); w.rows["title"].put("Log held"); ok(w.apply() and not msgs,"a held backup log is no error"); en.write_text=lg
Path(W,"~framenotes left.jpg").write_bytes(b"x"); w.open_folder(W); spin(1); ok(not any("~framenotes" in f for f in w.model.files),"unfinished copies aren't shown")
# --- data from another version
w.add_option(w.rows["photographer"].f,"Test Person"); w.star(w.rows["photographer"].f,"Test Person"); w.store.save_presets("filenames",{**w.store.filenames,"Mine":"#ROLL#"}); w.quiet_save(); shutil.copytree(R+"/data",OLD); (OLD/"presets.json").write_text('{"P":{"camera":"Nikon F3"}}'); w.leaving=True; w.close()
shutil.rmtree(R+"/data"); shutil.copytree(OLD,R+"/data"); s2=st.Store(); s2.create_missing(); v=s2.values["photographer"]; ok("Test Person" in v["options"] and "Test Person" in v["favorites"] and s2.filenames["Mine"]=="#ROLL#" and s2.presets.get("P")=={"camera":"Nikon F3"},"a copied data folder brings photographers, favourites and presets")
print("V14 FAILURES:",bad); shutil.rmtree(OLD,True); shutil.rmtree(R+"/data")
