# SPDX-License-Identifier: GPL-3.0-only
"""The list editor, definitions, checks, files edited by hand, film names as tags."""
import sys, os, shutil, time
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True)
import main as M, engine as en, fields as fl
W="/tmp/work21"; shutil.rmtree(W,True); os.makedirs(W)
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
d=LW.ListWindow(w,w.store); d.show(); spin(.4); ok(d.cur=="cameras" and len(d.m.rows)==390 and not d.odd.isEnabled(),"cameras shown, nothing to look at"); F=d.form
ok(all(d.side.item(i).sizeHint().height()>=32 for i in range(d.side.count())),"categories on the left have a set height"); css=app.styleSheet(); app.setStyleSheet(""); d2=LW.ListWindow(w,w.store); d2.show(); spin(.2); ok(d2.side.visualItemRect(d2.side.item(1)).height()>=32,"also when measured before the styling"); d2.reject(); app.setStyleSheet(css); spin(.2)
rows=lambda:[st.Store.label(e) for e in d.m.rows]
def pick(n): d.find.clear(); r=rows().index(n); d.pick([r]); spin(.05)
combo=lambda k:[F_(k).itemData(i) for i in range(F_(k).count())]; F_=lambda k:d.form[k][2]
d.find.setText("minolta x"); ok(all("Minolta" in x for x in rows()) and 3<len(rows())<30,"search: "+str(len(rows()))); pick("Sony DSLR-A500"); d.grab().save("/tmp/l1.png")
ok(combo("mount")==["","Minolta/Sony A","Sony E","Fixed"],"Sony only offers its own mounts: "+str(combo("mount"))); ok(d.form["film_format"][2].isHidden(),"no film format for a digital camera")
d.combos[1].setCurrentIndex(d.combos[1].findData("digital")); d.filter(); ok(len(rows())==102,"filter digital"); d.combos[0].setCurrentIndex(d.combos[0].findData("Sony")); d.filter(); ok(len(rows())==39,"and brand"); d.b["add"].click(); spin(.1); e=d.item(); ok(e["make"]=="Sony" and e["type"]=="digital" and F_("name").hasFocus(),"a new one takes the filters"); QTest.keyClicks(F_("name"),"ILCE-99"); F_("mount").setCurrentIndex(1); F_("mount").activated.emit(1); ok(e["name"]=="ILCE-99" and e["mount"]=="Minolta/Sony A" and d.isVisible() and not d.wrong(e),"typed and chosen "+str(e)); QTest.keyClick(F_("name"),Qt.Key_Return); ok(d.isVisible(),"Enter doesn't close the window")
[c.setCurrentIndex(0) for c in d.combos]; d.filter()
# incompatible
d.d["cameras"].append({"make":"Sony","name":"Wrong","type":"digital","mount":"Canon EF"}); d.d["cameras"].append({"make":"Nikkon","name":"F9","type":"film","mount":"Nikn F"}); d.new_rules(); d.filter(); ok(d.odd.text()=="Needs a look (2)" and d.odd.isEnabled(),d.odd.text()); d.odd.setChecked(True); ok(len(rows())==2,"filter for them"); d.pick([rows().index("Sony Wrong")]); spin(.2); btn=lambda:[d.tv.itemAt(i).widget() for i in range(d.tv.count())]; T=lambda:[x.text() for x in btn()]; ok(T()==["Incompatible: Sony has no cameras with Canon EF.","Allow Canon EF for Sony"] and "not allowed" in F_("mount").currentText(),str(T())); d.grab().save("/tmp/l2.png"); btn()[1].click(); spin(.2); ok(not d.wrong(d.d["cameras"][-2]) and "camera_brands" in d.changed,"allowed with one click"); d.odd.setChecked(True); d.pick([rows().index("Nikkon F9")]); spin(.1); print("   ",T()); F_("make").setCurrentText("nikon"); F_("make").lineEdit().editingFinished.emit(); spin(.1); ok(d.d["cameras"][-1]["make"]=="Nikon" and len(T())==2,"brand put right: "+str(T())); F_("mount").setCurrentIndex(F_("mount").findData("Nikon F")); F_("mount").activated.emit(1); spin(.1); ok(not d.odd.text().endswith(")"),"nothing left: "+d.odd.text()); d.odd.setChecked(False)
# lenses
d.go("lenses"); spin(.1); ok(d.cur=="lenses" and len(rows())==356,"lenses"); d.pick([5]); d.duplicate(); e=d.item(); ok(e["name"].endswith(" copy"),"copy"); d.combos[0].setCurrentIndex(d.combos[0].findData("Sigma")); d.filter(); d.add(); QTest.keyClicks(F_("name"),"24mm f/2.8"); F_("mount").open(); spin(.2); b=F_("mount").box; names=[b.item(i).text() for i in range(b.count())]; ok("Canon EF" in names and "Leica M" not in names,"Sigma's mounts only"); d.screen().grabWindow(0).save("/tmp/l3.png")
for n in ("Canon EF","Fixed"): b.item(names.index(n)).setCheckState(Qt.Checked)
F_("mount").pop.close(); spin(.1); e=d.item(); ok(e["mount"]==["Canon EF","Fixed"] and not F_("fits_cameras").isHidden() and any("built into" in x for x in T()),"built-in lens asks for its camera: "+str(e["mount"])+str(T()))
F_("mount").open(); spin(.1); b=F_("mount").box; i=next(b.item(i) for i in range(b.count()) if b.item(i).text()=="Fixed"); QTest.mouseClick(b.viewport(),Qt.LeftButton,pos=b.visualItemRect(i).center()); spin(.1); F_("mount").pop.close(); ok(e["mount"]=="Canon EF" and F_("fits_cameras").isHidden(),"clicking a row ticks it: "+str(e["mount"]))
# rename in definitions follows everywhere
d.go("mounts"); spin(.1); pick("Pentax K"); F_("name").selectAll(); QTest.keyClicks(F_("name"),"Pentax KA"); F_("name").editingFinished.emit(); ok(sum(c["mount"]=="Pentax KA" for c in d.d["cameras"])==12 and not any("Pentax K" in L.as_list(x["mount"]) for x in d.d["lenses"]) and "Pentax KA" in next(b for b in d.d["camera_brands"] if b["name"]=="Pentax")["mounts"],"a renamed mount follows"); F_("name").selectAll(); QTest.keyClicks(F_("name"),"Pentax K"); d.grab().save("/tmp/l4.png")
d.go("camera_brands"); spin(.1); ok(sum(c["mount"]=="Pentax K" for c in d.d["cameras"])==12,"also when leaving the list"); d.grab().save("/tmp/l5.png"); d.go("film_formats"); d.add(); QTest.keyClicks(F_("name"),"9x12"); d.go("films"); pick("Lucky 200"); d.grab().save("/tmp/l6.png"); ok(F_("tags").text()=="Lucky 200" and combo("process")[1]=="C-41","film: tag"); pick("Kodak Gold 200"); ok(F_("tags").text()=="Gold 200","own tag"); F_("tags").selectAll(); QTest.keyClicks(F_("tags"),"Gold 200, KG"); ok(F_("tags").text()=="Gold 200, KG" and d.item()["tags"]==["Gold 200","KG"],"several tags"); F_("tags").setText(""); F_("tags").textEdited.emit(""); ok(F_("tags").placeholderText()=="Gold 200" and d.item()["tags"]==[],"empty: made from the name"); F_("iso").selectAll(); QTest.keyClicks(F_("iso"),"4x00"); ok(d.item()["iso"]==400,"only digits"); F_("iso").selectAll(); QTest.keyClicks(F_("iso"),"200")
r=d.m.index(d.m.rows.index(d.item()),0); d.t.clicked.emit(r); ok(d.item()["favorite"] is True,"star"); d.fav.setChecked(True); ok(rows()==["Kodak Gold 200"],"favourites only"); d.fav.setChecked(False)
d.sort_by(3); z=[int(e["iso"]) for e in d.m.rows if e["iso"]]; ok(z==sorted(z) and d.m.rows[-1]["iso"]==3200,"sorted by number")
d.go("v:photographer"); d.add(); QTest.keyClicks(F_("name"),"Åsa Test"); d.add(); d.go("v:flash"); ok(len(d.d["v:photographer"])==1 and F_("name").isReadOnly() and not d.b["add"].isEnabled(),"empty ones vanish, EXIF words are fixed"); d.go("v:aperture"); d.pick([3]); d.move_by(-1); ok(d.d["v:aperture"][2]["name"]=="f/1.7","move up")
(DD/"scanners.json").write_text((DD/"scanners.json").read_text().replace("Perfection V500 Photo","Outside")); (DD/"cameras.json").write_text((DD/"cameras.json").read_text().replace('"name": "F2"','"name": "F2 by hand"'))      # someone edits by hand meanwhile
d.save(); s=st.Store(); ok(s.find("cameras","Sony ILCE-99") and s.find("cameras","Nikon F2 by hand") and s.find("cameras","Nikon F9") and s.values["photographer"]["options"]==["Åsa Test"] and s.find("films","Kodak Gold 200")["favorite"] and "9x12" in s.definitions["film_formats"] and s.find("scanners","Epson Outside"),"saved, and the edits by hand are kept"); ok(not s.to_check(),"nothing odd in the files "+str(s.to_check())); print((DD/"photographers.json").read_text(),(DD/"cameras.json").read_text()[:260])
w.lists_changed()
# edited by hand while the program is open
t=(DD/"cameras.json").read_text(); (DD/"cameras.json").write_text(t.replace("[\n",'[\n  {"make": "Sony", "name": "By hand", "type": "digital", "mount": "Canon FD"},\n',1)); w.presets_from_files(); ok(w.store.find("cameras","Sony By hand") and w.store.to_check()=={"cameras":1},"read by itself "+w.odd_ones()); sel(0); R_=w.rows; R_["camera"].put("Sony By hand"); w.show_list(R_["lens"]); spin(.2); p=R_["lens"].picker; ok(p.list.count()>3,"an incompatible camera still works, lenses for its mount: "+p.list.item(1).text()); p.close(); w.revert()
(DD/"cameras.json").write_text("[{,"); M.say=lambda *a:q.append(a[2]); q=[]; w.presets_from_files(); w.show_broken(); ok("cameras.json, line 1" in q[-1] and len(w.store.cameras)==390,q[-1][:150].replace("\n"," ")); (DD/"cameras.json").write_text(t); w.presets_from_files(); ok(not w.store.broken and w.store.find("cameras","Sony ILCE-99"),"fixed again")
# tags
for a,b in (("Lucky C200",["Film","Lucky","Lucky 200"]),("Kodak Gold 200",["Film","Kodak","Gold 200"]),("Kodak UltraMax 400",["Film","Kodak","UltraMax"]),("Fujifilm Provia 100F",["Film","Fujifilm","Provia"]),("Fujifilm Fujicolor 200",["Film","Fujifilm","Fuji 200"]),("CineStill 800T",["Film","CineStill","CineStill 800T"]),("Kodak Foo 9",["Film","Kodak","Foo 9"]),("My own film",["Film","My own film"])): ok(en.film_tags(a,w.store)==b,str(en.film_tags(a,w.store)))
c8=w.store.find("films","CineStill 800T"); c8["tags"]=["CineStill 800T","800T"]; ok(en.film_tags("CineStill 800T",w.store)==["Film","CineStill","CineStill 800T","800T"],"two tags"); w.et.run(["-overwrite_original","-XMP-AnalogExif:Film=Kodak Gold 200","-Subject=sea","-Subject=Film","-Subject=Kodak","-Subject=KodakGold200",P[5]]); w.et.run(["-overwrite_original","-XMP-AnalogExif:Film=Lucky C200","-Subject=LuckyC200",P[4]]); w.open_folder(W); spin(1.5); sel(4,5); w.update_old(); ok(g(5,"keywords")==["Sea, Film, Kodak, Gold 200"] and g(4,"keywords")[0].endswith("Film, Lucky, Lucky 200") and "LuckyC200" not in g(4,"keywords")[0],"old tags are replaced "+str((g(5,"keywords"),g(4,"keywords")))); sel(5); w.rows["film"].put("Fujifilm Provia 100F"); ok(w.rows["keywords"].text()=="Sea, Film, Fujifilm, Provia","another stock "+w.rows["keywords"].text()); w.rows["film"].put("CineStill 800T"); ok(w.rows["keywords"].text()=="Sea, Film, CineStill, CineStill 800T, 800T",w.rows["keywords"].text()); w.rows["film"].put("Kodak UltraMax 400"); ok(w.rows["keywords"].text()=="Sea, Film, Kodak, UltraMax",w.rows["keywords"].text()); w.revert()
# many
w.store.cameras+= [{"make":f"Brand{i%60}","name":f"Model {i}","type":"film","film_format":"35mm","mount":"M42","adapts":[],"favorite":False} for i in range(10000)]; t0=time.time(); d=LW.ListWindow(w,w.store); d.show(); spin(.05); t1=time.time(); d.find.setText("model 77"); t2=time.time(); d.find.setText(""); d.pick([100]); t3=time.time(); QTest.keyClicks(F_("name"),"x"); t4=time.time(); d.settled(); t5=time.time(); ok(t1-t0<2 and t2-t1<.3 and t4-t3<.15 and t5-t4<1,"10,000 cameras: open %.2f, search %.2f, type %.3f, check %.2f s"%(t1-t0,t2-t1,t4-t3,t5-t4)); d.changed=set(); d.reject()
import theme
theme.apply(app,"dark"); d=LW.ListWindow(w,w.store,"lenses"); d.d["lenses"][3]["mount"]="Canon FD"; d.new_rules(); d.filter(); d.label_side(); d.pick([d.m.rows.index(d.d["lenses"][3])]); d.show(); spin(.3); d.grab().save("/tmp/l7.png"); d.changed=set(); d.reject()
print("V21 FAILURES:",bad); w.leaving=True; w.close()
