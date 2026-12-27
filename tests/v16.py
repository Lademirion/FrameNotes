# SPDX-License-Identifier: GPL-3.0-only
"""Focal length follows the lens, tags are added by themselves."""
import sys, os, shutil, time
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True); import json as js; os.makedirs(R+"/data",exist_ok=True); open(R+"/data/fields.json","w").write(js.dumps([{**e,"show":True} for e in js.load(open(R+"/program/app/defaults/fields.json"))]))      # every field, also the ones that start out hidden
import main as M, engine as en, fields as fl
W="/tmp/work16"; shutil.rmtree(W,True); os.makedirs(W)
for i in range(1,7): shutil.copy(f"/tmp/samples/Roll12_0{i}.jpg",W)
et=en.ExifTool(); P=[f"{W}/Roll12_0{i}.jpg" for i in range(1,7)]
et.run(["-overwrite_original","-Make=SONY","-Model=DSLR-A500","-LensModel=DT 30mm F2.8 SAM","-FocalLength=30","-FocalLengthIn35mmFormat=45","-MaxApertureValue=2.8",*P[:3]]); et.run(["-overwrite_original","-Make=SONY","-Model=XYZ-9",P[3]]); et.run(["-overwrite_original","-Make=Nikon","-Model=F2","-LensModel=Nikkor 50mm",P[4]]); et.close()
sys.argv=["x"]; app,w=M.start(); w.resize(1440,900); S=w.store.settings; bad=0; S["preview_before_writing"]=False
def spin(s=.3):
    t=time.time()+s
    while time.time()<t: app.processEvents(); time.sleep(.005)
def ok(c,m):
    global bad
    bad+=not c; print("ok  " if c else "FAIL",m)
def sel(*n): m=w.grid.selectionModel(); m.clearSelection(); [m.select(w.model.index(i),M.QItemSelectionModel.Select) for i in n]; spin(.15)
g=lambda i,*k:[fl.read(fl.BY_ID[x],w.et.read([P[i]])[P[i]]) for x in k]; K=("camera","lens","scanner","scan_lens")
w.open_folder(W); spin(1.5); note=lambda:w.groups[fl.SCAN].note
R_=w.rows; t=lambda *k:[R_[x].text() for x in k]; X=("focal","focal35","max_aperture"); G=lambda i:g(i,*X)
sel(0); print("   ",t(*X)); R_["camera"].put("Minolta XD-5"); ok(t(*X)==["","",""] and R_["focal"].pending,"scanning lens moves, its focal length goes too"); R_["lens"].put("Minolta MD 50mm f/1.7"); ok(t(*X)==["50","50","f/1.7"],"prime lens: "+str(t(*X))); ok(R_["focal"].info.text()=="Follows the lens" and not R_["focal"].info.isHidden(),"says why"); R_["film"].put("CineStill 400D"); w.apply(); ok(G(0)==["50","50","f/1.7"],"written "+str(G(0))); ok(g(0,"keywords")==["Minolta XD-5, Minolta MD 50mm f/1.7, Film, CineStill, CineStill 400D"],"tags "+str(g(0,"keywords")))
sel(1); R_["lens"].put("Sony DT 16-50mm f/2.8 SSM"); ok(t("focal")==["30"] and not R_["focal"].pending,"zoom that fits: focal length stays"); R_["lens"].put("Minolta AF 70-210mm f/4"); ok(t("focal")==[""] and R_["focal"].pending,"zoom that doesn't fit: removed"); R_["focal"].put("135"); ok(t("focal")==["135"],"own value"); R_["lens"].put("Minolta MD 50mm f/1.7"); ok(t("focal")==["135"],"own value wins"); R_["focal"].revert(); ok(t("focal")==["50"],"undo own value: follows the lens"); R_["focal"].revert(); ok(t("focal")==["30"] and not R_["focal"].pending,"undo again: left alone"); R_["lens"].revert(); ok(t("lens",*X)==["DT 30mm F2.8 SAM","30","45","f/2.8"],"undoing the lens undoes all "+str(t("lens",*X)))
R_["lens"].put("Mystery lens"); ok(t("focal")==["30"],"unknown lens: untouched"); w.revert()
S["focal_from_lens"]=False; R_["lens"].put("Minolta MD 50mm f/1.7"); ok(t("focal")==["30"],"can be turned off"); w.revert(); S["focal_from_lens"]=True
for a,b in (("Nikon Nikkor 50mm f/1.4 AI-S",(50,50)),("NIKKOR Z 24-70mm f/2.8 S",(24,70)),("Leica Summicron-M 35mm f/2",(35,35)),("Holga lens",None),("KMZ Jupiter-8 50mm f/2",(50,50))): ok(en.lens_range(a)==b,a)
no=[w.store.label(e) for e in w.store.lenses if not en.lens_range(w.store.label(e))]; print("    lenses without a focal length in the name:",no)
# tags
sel(0); R_["film"].put("Kodak Gold 200"); w.apply(); ok(g(0,"keywords")==["Minolta XD-5, Minolta MD 50mm f/1.7, Film, Kodak, Gold 200"],"tag replaced: "+str(g(0,"keywords"))); R_["keywords"].put("beach, Minolta XD-5"); w.apply(); ok(g(0,"keywords")==["beach, Minolta XD-5"],"tags you take out stay out"); R_["iso"].put("400"); w.apply(); ok(g(0,"keywords")==["beach, Minolta XD-5"],"also after other changes")
S["tags_template"]="#FILM#, #CITY#, film photography, shot on #CAMERA#"; sel(3); R_["film"].put("Kodak Gold 200"); w.apply(); ok(g(3,"keywords")==["Film, Kodak, Gold 200, film photography, shot on SONY XYZ-9"] or g(3,"keywords")==["Film, Kodak, Gold 200, film photography"],"own template "+str(g(3,"keywords"))); S["tags_from_data"]=False; sel(4); R_["film"].put("Kodak Gold 200"); w.apply(); ok(g(4,"keywords")==[None],"tags off")
# photos edited earlier
S["tags_from_data"]=True; S["tags_template"]="#CAMERA#, #LENS#, #FILM#"; w.et.run(["-overwrite_original","-Make=Minolta","-Model=XD-5","-LensMake=Minolta","-LensModel=MD 50mm f/1.7","-XMP-AnalogExif:Film=CineStill 400D","-Subject=sea",P[2]]); w.open_folder(W); spin(1.5); sel(2,5); w.update_old(); ok(G(2)[0]=="50" and g(2,"keywords")==["Sea, Minolta XD-5, Minolta MD 50mm f/1.7, Film, CineStill, CineStill 400D"] and not w.changes(),"update earlier photos: "+str(G(2)+g(2,"keywords"))); ok(g(5,"keywords")==[None],"photo without data untouched"); q=[]; M.say=lambda *a:q.append(a[2]); w.update_old(); ok("already" in q[-1],q[-1])
import dialogs as D; d=D.Settings(w,w.store,5); d.show(); spin(.3); d.texts.tags.setFocus(); spin(.1); d.texts.chips["PROCESS"].click(); ok(d.texts.tags.text().endswith("#FILM#, #PROCESS#"),d.texts.tags.text()+" | "+d.texts.tags.show.text()); d.grab().save("/tmp/m1.png"); d.texts.tags.setText("#NOPE#"); ok(d.texts.problem(),d.texts.problem()); d.reject()
print("V16 FAILURES:",bad); w.leaving=True; w.close()
