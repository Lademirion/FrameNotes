# SPDX-License-Identifier: GPL-3.0-only
import sys, os, shutil, time, struct, json, hashlib, subprocess
from pathlib import Path
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True); shutil.copytree(R+"/program/app/defaults",R+"/data"); os.path.exists(R+"/data/news.json") and os.remove(R+"/data/news.json")
import main as M, engine as en, fields as fl, store as st, templates as tp, dialogs as D, theme
from PySide6.QtCore import Qt, QPoint, QTimer
from PySide6.QtWidgets import QPushButton
bad=0
def ok(c,m):
    global bad
    bad+=not c; print("ok  " if c else "FAIL",m)
g=lambda **k: k.get
full=dict(camera="Minolta XD-5",lens="Minolta MD 50mm f/1.7",film="CineStill 400D",scanner="Sony DSLR-A500",date="2026-01-24 14:30",aperture="f/2.8",shutter="1/125")
D_=tp.DESCRIPTIONS
ok(tp.describe(D_["Gear list"],g(camera="Minolta XD-5",film="CineStill 400D"))=="Gear:\nMinolta XD-5\nCineStill 400D","your usual description, missing lines left out"); ok(tp.describe(D_["Gear list with labels"],g(**full))=="-----GEAR-----\nCamera: Minolta XD-5\nLens: Minolta MD 50mm f/1.7\nFilm: CineStill 400D\nScanner: Sony DSLR-A500","with labels")
ok(tp.describe(D_["One line"],g(lens="L",scanner="S"))=="Gear: L, S",tp.describe(D_["One line"],g(lens="L",scanner="S"))); ok(tp.describe(D_["Gear list"],g())=="","no gear, no text")
ok(tp.stem("#YY#_#MM#_#DD#_#ORD#",g(**full),"x")=="26_01_24_\0","date name"); ok(tp.stem("#FILM# #APERTURE# #SHUTTER#",g(**full),"x")=="CineStill 400D f2.8 1-125","forbidden characters"); ok(tp.stem("#ROLL#_#FRAME#",g(frame="7"),"x")=="7","missing part"); ok(tp.problems("#FLIM#_#ORD#",True) and tp.problems("#ORD#",False),tp.problems("#FLIM#",True))
def rn(t,ph,here=(),**k): r=tp.rename_plan(t,[("/f/"+n,g(**d)) for n,d in ph],lambda f:[*here,*(n for n,_ in ph)],**k); return {os.path.basename(a):os.path.basename(b) for a,b in r.items()}
T="#YY#_#MM#_#DD#_#ORD#"; d1,d2=dict(date="2026-01-24"),dict(date="2026-01-25")
ok(rn(T,[("b10.jpg",d1),("b2.jpg",d1),("a.jpg",d2)])=={"b2.jpg":"26_01_24_01.jpg","b10.jpg":"26_01_24_02.jpg","a.jpg":"26_01_25_01.jpg"},"order per day, file order when there is no time"); ok(rn(T,[("b10.jpg",d1),("b2.jpg",d1),("a.jpg",d2)],restart=False)["a.jpg"]=="26_01_25_03.jpg","or right through")
ok(rn(T,[("z.jpg",dict(date="2026-01-24",frame="1")),("a.jpg",dict(date="2026-01-24",frame="2"))])=={"z.jpg":"26_01_24_01.jpg","a.jpg":"26_01_24_02.jpg"},"frame number decides"); ok(rn(T,[("26_01_24_07.jpg",d1)])=={},"a name that fits is kept"); ok(rn(T,[("n.jpg",d1)],["26_01_24_01.jpg","26_01_24_02.tif"])=={"n.jpg":"26_01_24_03.jpg"},"continues after what is there")
ok(rn(T,[("D1.ARW",d1),("D1.JPG",d1),("D2.ARW",d1)])=={"D1.ARW":"26_01_24_01.ARW","D1.JPG":"26_01_24_01.JPG","D2.ARW":"26_01_24_02.ARW"},"raw and jpeg stay together"); N="#YYYY#-#MM#-#DD#_#NAME#"; ok(rn(N,[("DSC1.jpg",d1)])=={"DSC1.jpg":"2026-01-24_DSC1.jpg"} and rn(N,[("2026-01-24_DSC1.jpg",d1)])=={},"old name used once only"); ok(rn(T,[("n.jpg",{})]) in ({"n.jpg":"01.jpg"},{}),"no date: "+str(rn(T,[("n.jpg",{})])))
# a stand-in for an ARW: TIFF structure, Sony names, a jpeg preview, some raw data
def arw(path,jpg):
    j=open(jpg,"rb").read(); raw=os.urandom(5000); ent=[]; extra=b""; n0,n1=9,3; base=8+2+n0*12+4; exif_at=base; exif_len=2+n1*12+4; pos=exif_at+exif_len
    def s(t,v): nonlocal extra; b=v.encode()+b"\0"; o=pos+len(extra); extra+=b+b"\0"*(len(b)%2); return struct.pack("<HHII",t,2,len(b),o)
    mk,md=s(271,"SONY"),s(272,"DSLR-A500"); dt=s(36867,"2026:01:24 14:30:00"); jp=pos+len(extra); rw=jp+len(j); L=lambda t,v:struct.pack("<HHII",t,4,1,v); S=lambda t,v:struct.pack("<HHIHH",t,3,1,v,0)
    ifd0=struct.pack("<H",n0)+L(256,4592)+L(257,3056)+mk+md+L(273,rw)+S(274,1)+L(279,len(raw))+L(513,jp)+L(514,len(j)); ifd0+=b""  # exif pointer replaces nothing
    ifd0=struct.pack("<H",n0)+L(256,4592)+L(257,3056)+mk+md+L(273,rw)+L(279,len(raw))+L(513,jp)+L(514,len(j))+L(34665,exif_at)+struct.pack("<I",0); ex=struct.pack("<H",n1)+S(34855,200)+dt+S(41986,0)+struct.pack("<I",0)
    open(path,"wb").write(struct.pack("<2sHI",b"II",42,8)+ifd0+ex+extra+j+raw)
W="/tmp/work12"; shutil.rmtree(W,True); os.makedirs(W); et=en.ExifTool()
for i in range(1,31): shutil.copy(f"/tmp/samples/Roll12_0{i%8+1}.jpg",f"{W}/_DSC{i:04}.jpg")
shutil.copy("/tmp/samples/scan 16bit.tif",W+"/_DSC0031.tif"); et.run(["-overwrite_original","-ImageDescription=SONY DSC","-Make=SONY","-Model=DSLR-A500","-LensModel=DT 30mm F2.8 SAM","-ISO=200","-FNumber=8","-ExposureTime=1/60","-DateTimeOriginal=2026:01:24 14:30:00","-Software=DSLR-A500 v1.00","-Copyright=x",*[str(p) for p in Path(W).glob("*.jpg")]])
b=open(W+"/_DSC0012.jpg","rb").read(); open(W+"/_DSC0012.jpg","wb").write(b[:-9000])         # makes ExifTool print a warning in the middle, like in your folder
arw(W+"/_DSC0040.ARW","/tmp/samples/Roll12_03.jpg"); rawhash=hashlib.md5(open(W+"/_DSC0040.ARW","rb").read()).hexdigest(); orig={p.name:hashlib.md5(p.read_bytes()).hexdigest() for p in Path(W).iterdir()}; et.close()
sys.argv=["x",W]; app,w=M.start(); w.move(10,10); w.resize(1440,880)
def spin(s=.4):
    t=time.time()+s
    while time.time()<t: app.processEvents(); time.sleep(.005)
def later(fn,ms=500):
    def go():
        d=app.activeModalWidget()
        if d is None or isinstance(d,D.Progress): QTimer.singleShot(200,go); return
        fn(d)
    QTimer.singleShot(ms,go)
btn=lambda d,t: next(b for b in d.findChildren(QPushButton) if t in b.text())
F=lambda: sorted(p.name for p in Path(W).iterdir() if p.is_file()); BK=lambda: sorted(p.name for p in Path(W,"_originals").iterdir() if p.suffix!=".json")
def sel(*rows): m=w.grid.selectionModel(); m.clearSelection(); [m.select(w.model.index(r),M.QItemSelectionModel.Select) for r in rows]; spin()
spin(4); er=[m["_error"] for m in w.meta.values() if "_error" in m]; ok(len(w.meta)==32 and not er,f"your error: all 32 photos are read {er[:1]}"); sel(0); ok(w.rows["camera"].text()=="SONY DSLR-A500" and w.rows["iso"].text()=="200","and the fields are filled in"); ok(w.store.find("cameras","SONY DSLR-A500")["type"]=="digital","A500 is in the list")
S=w.store.settings
def NT(t): w.store.filenames["T"]=t; S["file_name_preset"]="T"
NT(T); S["rename_files"]=True; w.film_anyway(); sel(0,1,2)
for k,v in {"camera":"Minolta XD-5","lens":"Minolta MD 50mm f/1.7","film":"CineStill 400D"}.items(): w.rows[k].put(v)
def pv(d): spin(.2); d.grab().save("/tmp/e1.png"); btn(d,"Write to").click()
later(pv); r=w.apply(); spin(); n=[f for f in F() if f.startswith("26_")]; ok(r and n==["26_01_24_01.jpg","26_01_24_02.jpg","26_01_24_03.jpg"],n); ok(BK()==["_DSC0001.jpg","_DSC0002.jpg","_DSC0003.jpg"] and all(hashlib.md5(Path(W,"_originals",x).read_bytes()).hexdigest()==orig[x] for x in BK()),"originals untouched, under their old names")
m=w.et.read([W+"/26_01_24_01.jpg"])[W+"/26_01_24_01.jpg"]; ok(m["XMP-dc:Description"]=="Gear:\nMinolta XD-5\nMinolta MD 50mm f/1.7\nCineStill 400D\nSony DSLR-A500",repr(m["XMP-dc:Description"])); ok(m.get("XMP-microsoft:LensModel")=="MD 50mm f/1.7" and m.get("XMP-microsoft:LensManufacturer")=="Minolta","lens for Windows Explorer"); ok(len(w.selected())==3 and w.rows["film"].text()=="CineStill 400D" and "XMP-FrameNotes:DescriptionBlock" not in w.rows,"still selected and shown after renaming")
# change the naming and the data again and again: never a second copy
for t in ("#FILM#_#ORD3#","#YYYY#-#MM#-#DD#_#ORD#","#CAMERA# #ORD#","#YY#_#MM#_#DD#_#ORD#"):
    NT(t); w.rows["iso"].put(str(100+len(t))); later(lambda d:btn(d,"Write to").click()); w.apply(); spin(.2); print("    ",[f for f in F() if not f.startswith("_DSC")])
ok(len(BK())==3 and len(F())==32,f"4 more renames: still {len(BK())} backups and {len(F())} files"); w.rows["film"].put("Lucky C200"); later(lambda d:btn(d,"Write to").click()); w.apply(); f=w.selected()[0]; m=w.et.read([f])[f]; ok(m["XMP-dc:Description"].count("Gear:")==1 and "Lucky C200" in m["XMP-dc:Description"] and "CineStill" not in m["XMP-dc:Description"],"new film: gear list replaced, not repeated"); ok(os.path.basename(f)=="26_01_24_01.jpg","and the name stays")
w.rows["description"].put("On the beach.\n\n"+m["XMP-dc:Description"]+"\n\nMore text"); later(lambda d:btn(d,"Write to").click()); w.apply(); S.__setitem__("description_preset","Gear list with labels"); w.rows["film"].put("Kodak Gold 200"); later(lambda d:btn(d,"Write to").click()); w.apply(); m=w.et.read([f])[f]; ok(m["XMP-dc:Description"]=="On the beach.\n\nMore text\n\n-----GEAR-----\nCamera: Minolta XD-5\nLens: Minolta MD 50mm f/1.7\nFilm: Kodak Gold 200\nScanner: Sony DSLR-A500",repr(m["XMP-dc:Description"]))
w.rows["film"].put("Kodak Portra 400"); w.rows["keywords"].put("beach"); later(lambda d:btn(d,"Write to").click()); w.apply(); m=w.et.read([f])[f]; ok(m["XMP-dc:Subject"] in ("beach",["beach"]),m["XMP-dc:Subject"])
later(lambda d:btn(d,"Restore").click()); w.restore(); spin(); ok("_DSC0001.jpg" in F() and not any(x.startswith("26_") for x in F()) and hashlib.md5(Path(W,"_DSC0001.jpg").read_bytes()).hexdigest()==orig["_DSC0001.jpg"],"restore brings back the original and its name"); ok(len(w.selected())==3,"selection follows")
# swapping names
a,b_=W+"/_DSC0005.jpg",W+"/_DSC0006.jpg"; h=lambda p:hashlib.md5(open(p,"rb").read()).hexdigest(); ha,hb=h(a),h(b_); dn,er=en.rename_all({a:b_,b_:a},w.store); ok(not er and h(a)==hb and h(b_)==ha,"two photos can swap names"); dn,er=en.rename_all({a:W+"/_DSC0007.jpg"},w.store); ok(er and os.path.exists(a),"never overwrites: "+er[0][1])
# raw
r=w.model.row[W+"/_DSC0040.ARW"]; w.grid.scrollTo(w.model.index(r)); sel(r); spin(1.5); ok(w.rows["camera"].text()=="SONY DSLR-A500" and w.rows["iso"].text()=="200" and w.model.pix.get(W+"/_DSC0040.ARW"),"ARW: data and preview shown"); print("    ",w.sub.text()); w.grab().save("/tmp/e2.png")
NT(T); w.rows["title"].put("Harbour"); w.rows["gps"].put("57.6348, 18.2948"); w.rows["rating"].put("4"); w.rows["software"].put("x"); later(lambda d:(d.grab().save("/tmp/e3.png"),btn(d,"Write to").click())); q=w.apply(); spin(); n=[x for x in F() if x.endswith((".ARW",".xmp"))]; ok(q and n==["26_01_24_01.ARW","26_01_24_01.xmp"],f"{n}"); ok(h(W+"/26_01_24_01.ARW")==rawhash,"the ARW itself is not changed at all"); ok(w.rows["title"].text()=="Harbour" and w.rows["gps"].text()=="57.634800, 18.294800" and w.rows["iso"].text()=="200",str({k:w.rows[k].text() for k in("title","gps","iso")}))
later(lambda d:btn(d,"Write to").click()); w.rows["title"].put("Quay"); w.apply(); spin(.2); ok(w.rows["title"].text()=="Quay" and len([x for x in F() if x.endswith(".xmp")])==1,"changed again in the same .xmp"); later(lambda d:btn(d,"Restore").click()); w.restore(); spin(); ok([x for x in F() if x.endswith((".ARW",".xmp"))]==["_DSC0040.ARW"] and h(W+"/_DSC0040.ARW")==rawhash,"restore removes the .xmp and gives the name back")
Path(W,"_DSC0040.xmp").write_text('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" xmlns:crs="http://ns.adobe.com/camera-raw-settings/1.0/" crs:Exposure2012="+0.50" crs:Version="15.0"/></rdf:RDF></x:xmpmeta>'); w.rows["title"].put("LR"); later(lambda d:btn(d,"Write to").click()); w.apply(); x=next(Path(W).glob("*.xmp")).read_text(); ok("+0.50" in x and "LR" in x and any(n.endswith(".xmp") for n in BK()),"Lightroom's edits in an existing .xmp are kept, and it is backed up")
# rename only
sel(8,9,10); before={x:h(W+"/"+x) for x in F()}; NT("Test #ORD3#"); later(lambda d:(d.grab().save("/tmp/e4.png"),btn(d,"Rename").click())); w.rename_only(); spin(); t=[x for x in F() if x.startswith("Test")]; ok(t==["Test 001.jpg","Test 002.jpg","Test 003.jpg"] and all(h(W+"/"+x) in before.values() for x in t),"rename without writing")
# the editor, with a real mouse
NT(T); S.__setitem__("description_preset","Gear list")
def xd(*a): subprocess.run(["xdotool",*map(str,a)],check=True)
def edit(d):
    t=d.texts; d.move(60,20); spin(.4); d.grab().save("/tmp/e5.png"); c=lambda o,p=None:(lambda q:(q.x(),q.y()))(o.mapToGlobal(p or o.rect().center()))
    ok("Example" in t.name.show.text() and not t.problem(),t.name.show.text()); xd("mousemove",*c(t.name.edit),"click",1); spin(.3); xd("key","End"); xd("type","_"); spin(.2); xd("mousemove",*c(t.chips["CAMERA"]),"click",1); spin(.4); ok(t.name.text()==T+"_#CAMERA#","click a box: "+t.name.text())
    x,y=c(t.chips["FILM"]); xd("mousemove",x,y,"mousedown",1); ex,ey=c(t.desc.edit,QPoint(150,95)); QTimer.singleShot(300,lambda:subprocess.Popen(f"xdotool mousemove {x-20} {y+5}; sleep .2; xdotool mousemove {ex+40} {ey}; sleep .2; xdotool mousemove {ex} {ey}; sleep .3; xdotool mouseup 1",shell=True)); spin(2.5); ok(t.desc.text().count("#FILM#")==2,"drag a box into the description: "+repr(t.desc.text()))
    t.name.set_text("#NOPE#"); ok(t.problem(),"mistakes are shown: "+t.problem()); t.name.set_text("Roll #ROLL# #ORD#");  t.desc.set_text(D_["Gear list"]); d.save()
later(edit,700); w.settings(5); ok(w.store.file_name()=="Roll #ROLL# #ORD#","saved"); print(Path(R,"data/settings.json").read_text()[-900:])
# lists from an older version get the new items once
s2=st.Store(); s2.settings["lists_version"]=1; s2.cameras=[e for e in s2.cameras if "DSLR-A" not in e["name"]]; k=len(s2.cameras); s2.add_new_items(); ok(s2.find("cameras","Sony DSLR-A500") and len(s2.cameras)>k,"older lists get the new cameras"); k=len(s2.cameras); s2.cameras.pop(); s2.add_new_items(); ok(len(s2.cameras)==k-1,"but only once")
print("V12 FAILURES:",bad); w.leaving=True; w.close()
