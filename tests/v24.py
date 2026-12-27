# SPDX-License-Identifier: GPL-3.0-only
"""Version 2.0.2: other names, tags in one spelling, shared lists, and comparing with the included lists."""
import sys, os, shutil, time
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True)
import main as M, engine as en, fields as fl
W="/tmp/work24"; shutil.rmtree(W,True); os.makedirs(W)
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
import json, store as st, lists as L, dialogs as D, listwindow as LW
from pathlib import Path
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication
DD=Path(R+"/data"); s=w.store; w.open_folder(W); spin(1.5); R_=w.rows; T=lambda k="keywords":R_[k].text()
# ---- other names
for a,b in (("Lucky C200","Lucky 200"),("Kodak Pantomatic X","Kodak Panatomic-X"),("Escura Scandinavia","Escura Nordic"),("Kodak Nothing",None)): e=s.find("films",a); ok((e and s.label(e))==b,f"{a} is {b}")
for a,b in (("Minolta X-370","Minolta X-300"),("KONICA MINOLTA MAXXUM 7D","Konica Minolta Dynax 7D"),("minolta xg 7","Minolta XG-2"),("Minolta SR-T 101","Minolta SR-T 101")): e=s.find("cameras",a); ok((e and s.label(e))==b,f"{a} is {b}")
ok(s.find("films","Lucky C200",True) is None and s.split("cameras","Minolta X-370")==("Minolta","X-370"),"what was typed is what is written")
c=s.cameras; s.cameras=c+[{"make":"Minolta","name":"Foo","nickname":"X-370"}]; ok(s.find("cameras","Minolta X-370") is None,"a name that two cameras share decides nothing"); s.cameras=c
al={}
for n in ("cameras","films"):
    for e in getattr(s,n):
        for a in [e["name"]]+L.words(e.get("nickname")): al.setdefault((n,st.loose(e["make"]+" "+a)),[]).append(e["name"])
ok(not [k for k,v in al.items() if len(v)>1],"no two items with the same name"); ok(not s.to_check(),"nothing odd in the included lists")
ok(not any(e.get("favorite") for n in st.LISTS for e in getattr(s,n)) and s.values["photographer"]=={"options":[],"favorites":[]},"no favourites, no photographer"); k=s.values["keywords"]["options"]; ok(len({x.lower() for x in k})==len(k) and all(x[0].isupper() or x[0].isdigit() for x in k) and {"Train","Infrastructure","Flower","Bokeh","Sakura"}<=set(k),"keywords capitalised, each once")
# ---- tags
rd=lambda i:w.et.read([P[i]])[P[i]]; g=lambda i,k:fl.read(fl.BY_ID[k],rd(i)); w.et.run(["-overwrite_original","-XMP-AnalogExif:Film=Lucky C200","-ISO=100","-Subject=film","-Subject=lucky c200","-Subject=train","-Subject=my own thing",P[5]]); w.open_folder(W); spin(1.5)
sel(5); w.update_old(); ok(g(5,"film")=="Lucky 200" and g(5,"keywords")=="Film, Train, my own thing, Lucky, Lucky 200","update: the film gets its name in the list, tags are capitalised: "+str((g(5,"film"),g(5,"keywords")))); ok(g(5,"iso")=="100","ISO is left alone: "+str(g(5,"iso"))); q=[]; M.say=lambda *a:q.append(a[2]); w.update_old(); ok(q and "up to date" in q[-1],"nothing left to do")
sel(4); R_["keywords"].put("film, beach"); R_["film"].put("Escura Showa"); ok(T().split(", ").count("Film")==1 and "film" not in T().split(", ") and T().endswith("Escura, Escura Showa"),"a typed “film” isn't doubled: "+T()); w.revert()
# ---- one list of formats and processes
ok(s.values["film_format"]["options"]==s.definitions["film_formats"] and s.values["process"]["options"]==s.definitions["film_processes"],"same lists"); f=fl.BY_ID["film_format"]; ok("35mm" in s.values["film_format"]["options"] and "135" not in s.values["film_format"]["options"],"35mm has one name")
s.values["film_format"]["options"].append("9x12"); s.values["film_format"]["favorites"].append("120"); s.save("values"); s2=st.Store(); ok("9x12" in s2.definitions["film_formats"] and s2.values["film_format"]=={"options":s2.definitions["film_formats"],"favorites":["120"]} and "options" not in json.loads((DD/"values.json").read_text())["film_format"],"added in the main window: it is in the definitions")
d=LW.ListWindow(w,s,"film_format"); d.show(); spin(.3); ok(d.cur=="film_formats" and "v:film_format" not in d.d and "v:process" not in d.d,"the list editor shows them once"); d.d["film_formats"]=[e for e in d.d["film_formats"] if e["name"]!="9x12"]; d.changed.add("film_formats"); d.save(); ok("9x12" not in s.values["film_format"]["options"] and "9x12" not in st.Store().values["film_format"]["options"] and s.values["film_format"]["favorites"]==["120"],"removed there: gone everywhere")
(DD/"values.json").write_text((DD/"values.json").read_text().replace('"film_format": {','"film_format": {"options": ["135", "Plate"], ')); s3=st.Store(); o=s3.values["film_format"]["options"]; ok("Plate" in o and "135" not in o and o.count("35mm")==1,"choices from an older file are kept, under one name")
# ---- an older data folder, and comparing
old=Path("/tmp/old24"); shutil.rmtree(old,True); old.mkdir(); was=st.DATA; st.DATA=old
inc=json.load(open(st.DEFAULTS/"definitions.json")); inc["mounts"]=[m for m in inc["mounts"] if m["name"]!="Minolta/Sony A"]+[{"name":"Minolta A","also_takes":[]},{"name":"Sony A","also_takes":["Minolta A"]}]; inc["camera_brands"]=[{"name":"Minolta","mounts":["Minolta SR","Minolta A"]},{"name":"Sony","mounts":["Sony A","Sony E"]}]; inc["lens_brands"]=[{"name":"Tamron","mounts":["Minolta A","Sony A","Nikon F"]},{"name":"Minolta","mounts":["Minolta SR","Minolta A"]}]
W_=lambda n,o:(old/f"{n}.json").write_text(json.dumps(o,ensure_ascii=False)); W_("definitions",inc); W_("settings",{"lists_version":3})
cam=lambda mk,n,m,**k:{"make":mk,"name":n,"type":"film","film_format":"35mm","mount":m,"adapts":[],"favorite":False,**k}
W_("cameras",[cam("Minolta","X-370","Minolta SR",favorite=True),cam("Minolta","X-300","Minolta SR"),cam("Minolta","Dynax 7D","Minolta A",type="digital",favorite=True),cam("Minolta","XG-7","Minolta SR"),cam("Sony","DSLR-A500","Sony A",type="digital",adapts=["Minolta A"]),cam("Mine","One","Sony A",nickname="Uno")])
W_("lenses",[{"make":"Tamron","name":"SP XR Di-II LD Aspherical (IF) 17-55mm f/2.8","mount":["Minolta A","Sony A"],"favorite":True},{"make":"Minolta","name":"Built","mount":"Fixed","fits_cameras":["Minolta X-370"],"favorite":False}])
W_("films",[{"make":"Lucky","name":"C200","iso":200,"process":"C-41","tags":["Lucky 200"],"favorite":True},{"make":"Kodak","name":"Gold 200","iso":160,"process":"","tags":[],"favorite":False}]); W_("scanners",[]); W_("values",{"keywords":{"options":["film","Zebra"],"favorites":["film"]},"process":{"options":["C-41","Bleach bypass"],"favorites":["C-41"]}})
o=st.Store(); o.create_missing(); o.add_new_items(); A="Minolta/Sony A"; m=[x["name"] for x in o.definitions["mounts"]]
ok(A in m and "Sony A" not in m and "Minolta A" not in m and next(x for x in o.definitions["mounts"] if x["name"]==A)["also_takes"]==[],"one mount"); ok(o.find("lenses","Tamron SP XR Di-II LD Aspherical (IF) 17-55mm f/2.8")["mount"]==A and o.find("cameras","Sony DSLR-A500")["mount"]==A and o.find("cameras","Sony DSLR-A500")["adapts"]==[] and o.find("cameras","Mine One")["mount"]==A,"lists follow"); ok({A}=={x for b in o.definitions["camera_brands"]+o.definitions["lens_brands"] for x in b["mounts"] if x.endswith(" A")},"brands follow")
names=[o.label(e) for n in st.LISTS for e in getattr(o,n)]; ok("Escura Showa" in names and "Nikon F55" in names and not {"Lucky 200","Minolta XG-2","Konica Minolta Dynax 7D"}&set(names),"new items are added, but not a second time under another name"); ok("Bleach bypass" in o.definitions["film_processes"],"own process kept"); b4={p.name:p.read_bytes() for p in old.glob("*.json")}; x=st.Store(); x.create_missing(); x.add_new_items(); ok(b4=={p.name:p.read_bytes() for p in old.glob("*.json")},"only once")
d=LW.ListWindow(w,o); d.show(); spin(.2); tips=d.tips(); by={(t.kind,t.item):t for t in tips}; ok(("rename","Minolta X-300") in by and ("rename","Konica Minolta Dynax 7D") in by and ("rename","Lucky 200") in by and ("rename","Minolta XG-2") in by and ("rename","Film") in by,"other names are found: "+str([k for k in by if k[0]=="rename"])); t=by[("differ","Kodak Gold 200, iso")]; ok(not t.on and t.mine=="160","what is different isn't ticked"); ok(by[("fill","Kodak Gold 200, process")].on,"what is empty is")
def look():
    c=app.activeModalWidget(); spin(.3); c.grab().save("/tmp/cmp.png"); look.n=len(c.chosen()); top=c.t.topLevelItem(0); top.setCheckState(0,Qt.Unchecked); spin(.1); look.none=len(c.chosen()); top.setCheckState(0,Qt.Checked); spin(.1); look.all=len(c.chosen()); c.ok.click()
QTimer.singleShot(400,look); d.cmp.click(); spin(.2); ok(look.none<look.n==look.all==sum(t.on for t in tips),f"tick or clear a whole group: {look.none} {look.n}"); d.grab().save("/tmp/lw.png"); ok(json.loads((old/"films.json").read_text())[0]["name"]=="C200","not saved yet"); ok({t.kind for t in d.tips()}=={"differ"},"only the differences are left"); d.save(); z=st.Store()
ok(z.find("cameras","Minolta X-300")["favorite"] and not z.find("cameras","Minolta X-370",True) and z.find("cameras","Konica Minolta Dynax 7D",True)["favorite"] and z.find("films","Lucky 200",True)["favorite"] and z.find("lenses","Tamron SP AF 17-50mm f/2.8 XR Di II LD Aspherical (IF)",True)["favorite"],"favourites come along"); ok(z.find("lenses","Minolta Built")["fits_cameras"]==["Minolta X-300"],"built-in lens follows its camera"); ok(z.find("cameras","Mine One",True)["nickname"]=="Uno" and "Zebra" in z.values["keywords"]["options"] and z.values["keywords"]["favorites"]==["Film"] and z.find("films","Kodak Gold 200")["iso"]==160,"your own things stay"); r=z.rules(); ok([z.label(e) for e in z.cameras if r.problems("cameras",e)]==["Mine One"],"only the brand it doesn't know is odd")
st.DATA=was; print("V24 FAILURES:",bad); w.leaving=True; w.close()
