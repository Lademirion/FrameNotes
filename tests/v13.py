# SPDX-License-Identifier: GPL-3.0-only
"""Version 1.3: edits belong to photos, location names, presets as text files."""
import sys, os, shutil, time, json, threading, http.server
from pathlib import Path
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True); shutil.copytree(R+"/program/app/defaults",R+"/data")
# a data folder as version 1.2 left it
Path(R,"data/settings.json").write_text(json.dumps({"name_template":"#YY#_#MM#_#DD#_#ORD#","description_template":"Gear: #CAMERA#\n[x] #FILM#","my_description_templates":{"Mine":"Shot on #FILM#"},"my_name_templates":{"Rolls":"#ROLL# #ORD#"},"map_may_use_internet":False}))
Path(R,"data/presets.json").write_text(json.dumps({"F3 [street]":{"camera":"Nikon F3","notes":"line one\n\nline three","film":"Kodak Portra 400"}}))
import main as M, dialogs as D, engine as en, fields as fl, store as st, mapview as mv, presetfiles as pf
from PySide6.QtCore import Qt, QTimer, QEvent
from PySide6.QtWidgets import QPushButton, QMessageBox
bad=0
def ok(c,m):
    global bad
    bad+=not c; print("ok  " if c else "FAIL",m)
W="/tmp/work13"; W2="/tmp/work13b"
for x in (W,W2): shutil.rmtree(x,True); os.makedirs(x)
for i in range(1,9): shutil.copy(f"/tmp/samples/Roll12_0{i}.jpg",W); shutil.copy(f"/tmp/samples/Roll12_0{i}.jpg",W2)
sys.argv=["x"]; app,w=M.start(); w.resize(1440,900)
def spin(s=.3):
    t=time.time()+s
    while time.time()<t: app.processEvents(); time.sleep(.005)
def later(fn,ms=400):
    def go():
        d=app.activeModalWidget()
        if d is None or isinstance(d,D.Progress): QTimer.singleShot(200,go); return
        fn(d)
    QTimer.singleShot(ms,go)
btn=lambda d,t: next(b for b in d.findChildren(QPushButton) if t in b.text())
def sel(*ns): m=w.grid.selectionModel(); m.clearSelection(); [m.select(w.model.index(n-1),M.QItemSelectionModel.Select) for n in ns]; spin(.15)
P=lambda n:f"{W}/Roll12_0{n}.jpg"; rd=lambda n:fl.read(fl.BY_ID["gps"],w.et.read([P(n)])[P(n)]); F=lambda n,k:fl.read(fl.BY_ID[k],w.et.read([P(n)])[P(n)])
# --- older settings
S=w.store.settings; PD=Path(R,"data/presets"); print(sorted(x.name for x in PD.iterdir()))
ok(w.store.file_name()=="#YYYY#_#MM#_#DD#_#ORD#","the old default name now uses the year with 4 numbers"); ok(w.store.description()=="Gear: #CAMERA#\n[x] #FILM#" and S["description_preset"]=="My own text","own description from 1.2 kept, also with a [ in it"); ok("Mine" in w.store.descriptions and w.store.filenames.get("Rolls")=="#ROLL# #ORD#" and "One line" in w.store.descriptions,"saved ones moved")
ok(w.store.presets.get("F3 (street)")=={"camera":"Nikon F3","notes":"line one\n\nline three","film":"Kodak Portra 400"} and not Path(R,"data/presets.json").exists(),"field preset moved: "+str(w.store.presets)); print((PD/"field presets.txt").read_text()[-150:]); ok("_template\"" not in Path(R,"data/settings.json").read_text().replace("tags_template",""),"nothing left in settings.json")
# --- the reported bug
w.open_folder(W); spin(2); sel(1); g=w.rows["gps"]; g.put("57.6348, 18.2948"); g._tidy(); spin(.1)
ok(w.rows["city"].text()=="Visby" and w.rows["region"].text()=="Gotland" and w.rows["country"].text()=="Sweden","typed position fills in the place without internet: "+", ".join(w.rows[k].text() for k in("place","city","region","country")))
sel(2); ok(g.text()=="" and not g.pending and w.rows["city"].text()=="","the next photo does not get the position"); ok("1 photo haven't" in w.pend.text() or "Changes for 1 photo" in w.pend.text(),w.pend.text())
g.put("35.6614, 139.6680"); g._tidy(); print("    Tokyo:",[w.rows[k].text() for k in("place","city","region","country")]); sel(3,4); g.put("59.3293, 18.0686"); g._tidy(); spin(.1); w.grab().save("/tmp/g1.png"); print("   ",w.pend.text())
sel(1); ok(g.text()=="57.634800, 18.294800" and g.pending,"photo 1 still has its own"); sel(1,2); ok(g.mixed and g.edit.placeholderText()=="Different values" and g.undo.isVisibleTo(w),"both selected: different values"); w.grab().save("/tmp/g2.png")
w.rows["iso"].put("400"); sel(1); ok(w.rows["iso"].text()=="400" and g.text().startswith("57.6"),"adding a field to both keeps each position"); sel(1,2); g.put("10, 10"); sel(2); ok(g.text().startswith("10"),"typing over different values sets both"); sel(1); g.put("57.6348, 18.2948"); sel(2); w.revert(); ok(not g.pending and len(w.changes())==3,"revert only touches the selected photo")
sel(5); ok(not w.b_rev.isEnabled() and w.b_apply.isEnabled(),"revert off, apply on"); sel(); later(lambda d:(d.grab().save("/tmp/g3.png"),btn(d,"Write to 3").click())); r=w.apply(); spin(); ok(r is True and [rd(i) for i in range(1,6)]==["57.634800, 18.294800",None,"59.329300, 18.068600","59.329300, 18.068600",None],f"written per photo {[rd(i) for i in range(1,6)]}"); ok(F(3,"city")=="Stockholm" and F(1,"country")=="Sweden","with the places"); ok(not w.changes() and not w.model.edited,"nothing left waiting")
for p,want in (((35.6614,139.6680),"Tokyo"),((34.4090,133.2050),"Onomichi"),((59.3150,18.0730),"Stockholm"),((40.7590,-73.9850),"Manhattan"),((51.5136,-0.1365),"London"),((67.8558,20.2253),"Kiruna"),((0,-30),None)): x=w.whereabouts(*p); ok(x.get("city")==want,f"{p}: {x}")
# invalid value on a photo that isn't selected
sel(6); w.rows["shutter"].put("abc"); sel(7); w.rows["title"].put("T"); ok(not w.b_apply.isEnabled() and "Roll12_06" in w.pend.text(),w.pend.text()); w.revert_all(); ok(not w.changes(),"revert all")
# filled in before selecting; toggling off; loading another folder
sel(); w.rows["title"].put("Before"); ok("Select the photos to" in w.pend.text(),w.pend.text()); sel(5,6); ok(w.rows["title"].text()=="Before","goes to the photos selected next"); sel(7); ok(w.rows["title"].text()=="","and no others")
sel(3,5); g.toggle.click(); sel(3); ok(g.pending and g.value is None,"toggle off on a selection"); sel(5); ok(not g.is_on(),"nothing to remove there")
later(lambda d:(print("   ",d.text().replace("\n"," ")),btn(d,"Stay").click())); w.open_folder(W2); ok(w.folder==W and w.changes(),"asks before leaving a folder with unwritten changes"); w.open_folder(W); spin(1); ok(len(w.changes())==3,"refresh keeps them"); w.revert_all()
# default preset
S["default_preset"]="F3 (street)"; w.open_folder(W2); spin(1); ok(not w.changes(),"default preset alone changes nothing"); sel(1); ok(w.rows["camera"].text()=="Nikon F3" and len(w.changes())==1,"but is filled in for the selected photo"); sel(2); w.rows["title"].put("x"); sel(3); ok([len(x) for x in w.changes().values()]==[6,5],"edited photos keep it: "+str([len(x) for x in w.changes().values()])); w.leaving=False; S["default_preset"]=""; w.revert_all()
# --- presets by hand in a text editor
f=PD/"file names.txt"; f.write_text(f.read_text().replace("[Roll and frame]\n#ROLL#_#FRAME#\n","")+"\n[By hand åäö]\n#YYYY#-#CITY#-#ORD3#\n",encoding="utf-8"); ok(w.presets_from_files() and "By hand åäö" in w.store.filenames and "Roll and frame" not in w.store.filenames,"added and deleted by hand")
f=PD/"field presets.txt"; f.write_text(f.read_text()+"\n[Typed]\ncamera = Minolta XD-5\nFilm stock = CineStill 400D\nCamra = x\n",encoding="utf-8"); w.presets_from_files(); ok(w.store.presets["Typed"]=={"camera":"Minolta XD-5","film":"CineStill 400D"} and w.preset.findData("Typed")>0 and "Camra" in w.store.warnings[0],str(w.store.warnings)); ok(w.store.presets.get("XD-5 with CineStill") is None,"the example in the note doesn't count")
w.open_folder(W); spin(1); sel(1)
def edit(d):
    t=d.texts; spin(.3); d.grab().save("/tmp/g4.png"); t.desc.choose("Gear list"); t.desc.set_text("Gear:\n#CAMERA#\n#CITY#"); orig=mv.__name__
    import templateui as T; T.QInputDialog.getText=lambda *a,**k:("New one",True); t.desc.save_as(); ok(t.desc.all["Gear list"].endswith("#SCANNER#") and t.desc.now=="New one","save as new leaves the first one alone"); t.name.choose("Date and old name"); t.name.delete(); t.name.choose("By hand åäö")
    f=PD/"descriptions.txt"; f.write_text(f.read_text()+"\n[While open]\n#FILM#\n")            # edited outside at the same moment
    d.tabs.setCurrentIndex(5); d.pl.setCurrentRow(1); spin(.1); ok("Film stock = CineStill 400D" in d.pd.toPlainText(),repr(d.pd.toPlainText())); d.pd.setPlainText("Camera = Minolta XD-5\nISO = 400\nNope = 1"); ok("Nope" in d.pbad.text(),d.pbad.text()); spin(.1); d.grab().save("/tmp/g5.png"); d.pd.setPlainText("Camera = Minolta XD-5\nISO = 400"); d.save()
later(edit); w.settings(6); D_=w.store.descriptions; ok("While open" in D_ and D_["New one"]=="Gear:\n#CAMERA#\n#CITY#" and S["description_preset"]=="New one","saved, and the edit made meanwhile is kept "+str((D_,S["description_preset"]))); ok("Date and old name" not in w.store.filenames and w.store.file_name()=="#YYYY#-#CITY#-#ORD3#","deleted in Settings"); ok(w.store.presets["Typed"]=={"camera":"Minolta XD-5","iso":"400"} and "Date and old name" not in (PD/"file names.txt").read_text(),"preset edited in Settings")
s2=st.Store(); ok((s2.presets,s2.descriptions,s2.filenames)==(w.store.presets,w.store.descriptions,w.store.filenames),"same after a restart"); (PD/"descriptions.txt").unlink(); s2=st.Store(); s2.create_missing(); ok(list(s2.descriptions)==["Gear list","Gear list with labels","One line"] and (PD/"descriptions.txt").exists() and s2.description().startswith("Gear:"),"deleting the file brings the starters back")
# --- map with a stand-in for OpenStreetMap
asked=[]; slow=[0]
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s):
        asked.append(s.path); time.sleep(slow[0]) if "reverse" in s.path else None
        b=json.dumps({"category":"tourism","name":"Lilla Torget" if "xx" in s.path else "Little Square","address":{"suburb":"Innerstaden","town":"Visby","county":"Gotland County","country":"Sverige" if "xx" in s.path else "Sweden"}}).encode() if "reverse" in s.path else b"x"; s.send_response(200); s.end_headers(); s.wfile.write(b)
    def log_message(*a): pass
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start(); B=f"http://127.0.0.1:{srv.server_port}"; mv.REVERSE=B+"/reverse"; S["map_tiles"]=B+"/{z}/{x}/{y}"
w.revert_all(); g=w.rows["gps"]; sel(5); r5=lambda:[w.rows[k].text() for k in("place","city","region","country")]
def m1(d): d.pos.setText("57.6348, 18.2948"); spin(1.6); ok(not asked,"nothing is sent before the map is allowed"); ok("Visby" in d.where.text(),d.where.text()); d.grab().save("/tmp/g6.png"); d.ok.click()
later(m1); w.show_map(g); ok(r5()==["","Visby","Gotland","Sweden"],r5()); sel(6); ok(r5()==[""]*4 and g.text()=="","other photo untouched by the map"); S["map_may_use_internet"]=True; slow[0]=.6
def m2(d): d.pos.setText("57.6340, 18.2940"); spin(.1); d.ok.click(); ok(d.isVisible() and "One moment" in d.ok.text(),"waits for the name"); d.grab().save("/tmp/g7.png")
later(m2); w.show_map(g); ok(r5()==["Little Square","Visby","Gotland County","Sweden"],r5()); ok(sum("reverse" in a for a in asked)==1,"one question")
def m3(d): d.lang.setCurrentIndex(1); d.names(); d.pos.setText("57.6341, 18.2941"); spin(2.2); d.ok.click()
later(m3); w.show_map(g); ok(r5()==["Lilla Torget","Visby","Gotland County","Sverige"],r5()); n=len([a for a in asked if "reverse" in a])
def m4(d): d.fill.setChecked(False); d.pos.setText("1, 1"); spin(1.5); ok(not d.where.isVisible(),"names off"); d.ok.click()
later(m4); w.show_map(g); ok(r5()[0]=="Lilla Torget" and len([a for a in asked if "reverse" in a])==n,"switched off: nothing asked or changed")
srv.shutdown(); S["fill_in_location"]=True; S["location_language"]="en"; mv.REVERSE="http://127.0.0.1:9/reverse"; later(lambda d:(d.pos.setText("59.3293, 18.0686"),spin(2),d.ok.click())); w.show_map(g); ok(r5()==["","Stockholm","Stockholm","Sweden"],"internet down: own list used "+str(r5()))
print("V13 FAILURES:",bad); w.leaving=True; w.close()
