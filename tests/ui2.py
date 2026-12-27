# SPDX-License-Identifier: GPL-3.0-only
"""Drives the real window like a user would and checks the files afterwards."""
import sys, os, shutil, time, json, hashlib
from pathlib import Path
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app")
W="/tmp/work2"; shutil.rmtree(W,True); shutil.copytree("/tmp/samples",W); shutil.rmtree(R+"/data",True); shutil.copytree(R+"/program/app/defaults",R+"/data")
import main as M, dialogs as D, engine as en, fields as fl
from PySide6.QtCore import Qt, QTimer, QPoint, QEvent
from PySide6.QtGui import QKeyEvent, QMouseEvent
from PySide6.QtWidgets import QMessageBox, QPushButton
sys.argv=["x"]; app,w=M.start(); bad=0
def spin(s=.3):
    t=time.time()+s
    while time.time()<t: app.processEvents(); time.sleep(.005)
def ok(c,m):
    global bad
    if not c: bad+=1
    print("ok  " if c else "FAIL",m)
def later(fn,ms=400):
    def go():
        d=app.activeModalWidget()
        if d is None or isinstance(d,D.Progress): QTimer.singleShot(200,go); return
        fn(d)
    QTimer.singleShot(ms,go)
def btn(d,text): return next(b for b in d.findChildren(QPushButton) if text in b.text())
def key(o,text):
    for ch in text: app.sendEvent(o,QKeyEvent(QEvent.KeyPress,0,Qt.NoModifier,ch))
def sel(*names):
    sm=w.grid.selectionModel(); sm.clearSelection()
    for n in names: sm.select(w.model.index(w.model.row[os.path.join(W,n)]),M.QItemSelectionModel.Select)
    spin()
def read(n): m=w.et.read([os.path.join(W,n)]); return next(iter(m.values()))
sig=lambda n: hashlib.md5(Path(W,n).read_bytes()).hexdigest()
spin(.5); w.grab().save("/tmp/a0.png"); ok(not w.b_apply.isEnabled() and not w.b_rev.isEnabled(),"nothing to apply at start"); w.close_test=1
w.open_folder(W); spin(3); ok(len(w.model.files)==16 and w.recent.count()==1,"folder opened, 16 files, in Recent")
ok(sum(1 for v in w.model.pix.values() if v)>=6,"thumbnails made"); ok("Files: 16" in w.count.text() and "Selected" not in w.count.text(),w.count.text())
others=sig("Roll12_05.jpg"); sel("Roll12_01.jpg","Roll12_02.jpg","scan 16bit.tif"); ok("Selected: 3" in w.count.text(),w.count.text())
e=w.rows["camera"].edit; e.setFocus(); key(e,"Nikon F3"); ok(w.rows["camera"].is_on() and w.rows["camera"].pending,"typing switches the field on")
w.rows["shutter"].put("abc"); ok(not w.b_apply.isEnabled(),"apply blocked by an error"); w.rows["shutter"].revert()
w.rows["film"].put("Kodak Portra 400"); w.rows["aperture"].put("2,8"); w.rows["iso"].put("800"); w.rows["scanner"].put("Epson Perfection V600 Photo"); w.rows["gps"].put("59.3293, 18.0686"); spin()
w.grab().save("/tmp/a1.png")
later(lambda d:(d.grab().save("/tmp/a2.png"),btn(d,"Go back").click())); r=w.apply(); ok(r is False and sig("Roll12_01.jpg")==hashlib.md5(Path("/tmp/samples/Roll12_01.jpg").read_bytes()).hexdigest() and w.pending(),"Go back writes nothing and keeps the edits")
later(lambda d:btn(d,"Write to").click()); r=w.apply(); spin(); ok(r is True and not w.pending(),"written")
m=read("scan 16bit.tif"); ok((m["EXIF:Make"],m["EXIF:Model"],m["EXIF:FNumber"],m["XMP-AnalogExif:Film"])==("Nikon","F3","2.8","Kodak Portra 400"),"values are in the TIFF")
ok(sig("Roll12_05.jpg")==others,"unselected photo untouched"); ok(Path(W,"_originals","Roll12_01.jpg").read_bytes()==Path("/tmp/samples/Roll12_01.jpg").read_bytes(),"backup identical to the original")
ok(w.rows["camera"].text()=="Nikon F3" and not w.rows["camera"].pending,"panel shows the new values"); w.grab().save("/tmp/a3.png")
sel("Roll12_01.jpg","Roll12_03.jpg"); ok(w.rows["camera"].edit.placeholderText()=="Only in 1 of 2 photos",w.rows["camera"].edit.placeholderText())
sel("Roll12_01.jpg"); w.rows["gps"].toggle.click(); ok(w.rows["gps"].edit.placeholderText()=="Will be removed","toggle off = will be removed")
w.rows["gps"].toggle.click(); ok(not w.pending() and w.rows["gps"].text().startswith("59.3293"),"toggle back on restores the value"); w.rows["gps"].toggle.click()
later(lambda d:btn(d,"Write to").click()); w.apply(); spin(); m=read("Roll12_01.jpg"); ok(not any("GPS" in k for k in m) and m["EXIF:Model"]=="F3","GPS removed, the rest kept")
sel("Roll12_04.jpg"); w.rows["camera"].put("Nikon D750"); spin(.1); ok(not w.rows["film"].edit.isEnabled() and not w.rows["scanner"].toggle.isEnabled(),"digital camera switches off film fields"); w.revert(); ok(w.rows["film"].edit.isEnabled(),"and back on")
w.rows["camera"].put("Leica M6"); w.show_list(w.rows["lens"]); p=w.rows["lens"].picker; t={x for _,i in p.sections for x,_ in i}; ok("Leica Summicron-M 35mm f/2" in t and "KMZ Jupiter-8 50mm f/2" in t and "Nikon Nikkor 50mm f/1.4 AI-S" not in t,"lens list follows the mount, M39 allowed"); p.close()
w.rows["camera"].put("Olympus XA"); w.show_list(w.rows["lens"]); p=w.rows["lens"].picker; ok([x for _,i in p.sections for x,_ in i]==["Olympus F.Zuiko 35mm f/2.8"],"built-in lens only"); p.close(); w.revert()
w.star(w.rows["film"].f,"Kodak Portra 400"); w.show_list(w.rows["film"]); spin(); p=w.rows["film"].picker; ok(p.sections[0][0]=="Favourites" and p.sections[1]==("Kodak",[("Kodak Portra 400",True)]),"favourite on top"); p.search.setText("svema"); spin(.1); ok(p.add.isVisible(),"offers to add"); p.search.setText("port 400"); p.grab().save("/tmp/a4.png"); p.search.setText("Svema Foto 64"); p.add.click(); ok(w.store.find("films","Svema Foto 64") and "Svema" in Path(R,"data/films.json").read_text(),"new film saved to the text file"); w.revert()
# scanner = digital camera, with its own lens list
w.revert(); sel("Roll12_06.jpg"); r=w.rows["scanner"]; w.show_list(r); p=r.picker; p.search.setText("a7 iv"); spin(.1); ok([p.list.item(i).text() for i in range(p.list.count())][:3]==["Digital cameras","Sony","Sony ILCE-7M4"],"scanner list finds a digital camera by its everyday name"); p.grab().save("/tmp/d1.png"); p.choose("Sony ILCE-7M4")
r=w.rows["scan_lens"]; ok(r.edit.isEnabled(),"scanner lens on for a camera"); w.show_list(r); p=r.picker; t=[x for _,i in p.sections for x,_ in i]; ok("Sony FE 90mm f/2.8 Macro G OSS" in t and "Sigma 70mm f/2.8 DG Macro Art" in t and "Leica Summicron-M 50mm f/2" not in t,"scanner lenses match the scanning camera"); p.grab().save("/tmp/d2.png"); p.choose("Sony FE 90mm f/2.8 Macro G OSS")
w.rows["camera"].put("Leica M6"); w.show_list(w.rows["lens"]); t=[x for _,i in w.rows["lens"].picker.sections for x,_ in i]; w.rows["lens"].picker.close(); ok("Leica Summicron-M 50mm f/2" in t and "Sony FE 90mm f/2.8 Macro G OSS" not in t,"camera lens list is separate")
w.grab().save("/tmp/d3.png"); later(lambda d:btn(d,"Write to").click()); w.apply(); m=read("Roll12_06.jpg"); ok((m.get("EXIF:Model"),m.get("XMP-AnalogExif:Scanner"),m.get("XMP-FrameNotes:ScannerLens"),m.get("XMP-FrameNotes:ScannerLensMaker"))==("M6","Sony ILCE-7M4","Sony FE 90mm f/2.8 Macro G OSS","Sony"),"camera scan written")
sel("Roll12_05.jpg"); w.rows["scanner"].put("Epson Perfection V600 Photo"); ok(not w.rows["scan_lens"].edit.isEnabled(),"scanner lens off for a real scanner"); w.revert(); ok(w.rows["scan_lens"].edit.isEnabled() and w.rows["scan_lens"].edit.placeholderText()=="Not set","and back to normal")
w.rows["camera"].put("Sony ILCE-7M4"); spin(.1); w.grab().save("/tmp/d4.png"); ok(w.groups[fl.SCAN].note.isVisible(),"digital photo: link to turn film fields on"); w.film_anyway(); ok(w.rows["film"].edit.isEnabled(),"film fields can be turned on"); w.store.settings["film_fields_for_digital"]=False; w.revert()
w.star(w.rows["scanner"].f,"Sony ILCE-7M4"); ok(w.store.find("cameras","Sony ILCE-7M4")["favorite"],"camera favourite from the scanner list"); ok(not any("width" in r.f.label.lower() for r in w.rows.values()),"scan width is gone")
# presets
sel("Roll12_02.jpg"); later(lambda d:(d.name.setCurrentText("Test å"),d.grab().save("/tmp/a5.png"),d.save())); w.save_preset(); ok("Test å" in w.store.presets,"preset saved: "+", ".join(w.store.presets.get("Test å",{})))
sel("Roll12_06.jpg"); w.use_preset("Test å"); ok(w.rows["camera"].value=="Nikon F3","preset fills fields"); w.revert(); ok(not w.pending(),"revert")
# settings: custom field, hide a field, backups off
def st1(d):
    d.tabs.setCurrentIndex(3); spin(.1); d.grab().save("/tmp/a6.png"); d.tabs.setCurrentIndex(4); d.grab().save("/tmp/a7.png"); d.tabs.setCurrentIndex(5); d.grab().save("/tmp/a8.png"); d.tabs.setCurrentIndex(0); d.grab().save("/tmp/a9.png")
    d.checks["make_backups"].setChecked(False)
    for r in range(d.fl.count()):
        if d.fl.item(r).data(Qt.UserRole)["id"]=="notes": d.fl.item(r).setCheckState(Qt.Unchecked)
    d.dp.setCurrentIndex(1); d.default=d.dp.currentData(); d.save()
later(st1); w.settings(0); ok("notes" not in w.rows and not w.store.settings["make_backups"] and w.store.settings["default_preset"]=="Test å","settings saved")
later(lambda d:(d.name.setText("Push / pull"),d.grab().save("/tmp/b1.png"),d.add())); w.add_field(); spin(); k="my:XMP-FrameNotes:PushPull"; ok(k in w.rows,"own field added")
later(lambda d:(d.std.setChecked(True),spin(.5),d.find.setText("humid"),d.list.setCurrentRow(0),d.add())); w.add_field(); spin(); ok("my:EXIF:Humidity" in w.rows,"standard tag added")
sel("Roll12_07.jpg"); w.rows[k].put("+1"); w.rows["my:EXIF:Humidity"].put("55"); later(lambda d:(d.grab().save("/tmp/b2.png"),btn(d,"Write to").click())); w.apply(); m=read("Roll12_07.jpg"); ok(m.get("XMP-FrameNotes:PushPull")=="+1" and m.get("EXIF:Humidity")=="55","own field written"); ok(not Path(W,"_originals","Roll12_07.jpg").exists(),"no backup when switched off")
# broken file in a batch: the others still get written, message shown
sel("broken.jpg","Roll12_08.jpg"); w.rows["iso"].put("100"); msgs=[]
def chain(d):
    btn(d,"Write to").click(); later(lambda q:(msgs.append(q.text()),q.accept()))
later(chain); r=w.apply(); spin(); ok(r is False and msgs and "broken.jpg" in msgs[0],"broken file reported: "+(msgs[0].replace("\n"," ") if msgs else "")); ok(read("Roll12_08.jpg").get("EXIF:ISO")=="100","and the good one written")
# cancel prompt
later(lambda d:btn(d,"Keep editing").click()); w.close(); ok(w.isVisible(),"Cancel asks first when something is filled in"); w.revert()
# restore
sel("Roll12_01.jpg"); later(lambda d:btn(d,"Restore").click()); w.restore(); ok(sig("Roll12_01.jpg")==hashlib.md5(Path("/tmp/samples/Roll12_01.jpg").read_bytes()).hexdigest(),"restored from backup")
# broken text file
Path(R,"data/films.json").write_text('[\n {"make": "x" "name": "y"}\n]'); later(lambda d:(msgs.append(d.text()),d.accept())); w.reload(); ok("films.json, line 2" in msgs[-1],"typing mistake reported with line number"); later(lambda d:d.accept()); w.star(w.rows["film"].f,"Kodak Portra 400"); ok('"x" "name"' in Path(R,"data/films.json").read_text(),"and the file isn't overwritten")
# same-name extras, zoom, okay
w.step_zoom(1); w.step_zoom(1); spin(.5); sel("scan 16bit.tif"); w.grab().save("/tmp/b3.png"); w.rows["lab"].put("Lab X"); later(lambda d:btn(d,"Write to").click()); w.okay(); spin(.3); ok(not w.isVisible(),"Okay writes and closes"); ok(json.loads(Path(R,"data/settings.json").read_text())["zoom_percent"]==150,"settings remembered")
et=en.ExifTool(); m=et.read([W+"/scan 16bit.tif"]); ok(next(iter(m.values())).get("XMP-AnalogExif:Lab")=="Lab X","Okay's value is in the file"); et.close(); print("UI FAILURES:",bad)
