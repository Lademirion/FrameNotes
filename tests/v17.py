# SPDX-License-Identifier: GPL-3.0-only
"""The scan's exposure is cleared, ISO follows the film, film tags."""
import sys, os, shutil, time
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True)
import main as M, engine as en, fields as fl
W="/tmp/work17"; shutil.rmtree(W,True); os.makedirs(W)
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
w.open_folder(W); spin(1.5); R_=w.rows; t=lambda *k:[R_[x].text() for x in k]; X=("iso","aperture","shutter"); note=0
sel(0,1); ok(t(*X)==["100","f/8","1/60"],str(t(*X))); R_["camera"].put("Minolta XD-5"); ok(t(*X)==["","",""] and all(R_[k].pending for k in X),"the scan's exposure is cleared"); ok(not R_["date"].pending and t("date")[0].startswith("2026-01-24"),"date stays"); spin(.6); w.grab().save("/tmp/n1.png"); ok(not R_["iso"].toggle.isChecked(),"switched off")
R_["film"].put("Lucky C200"); ok(t("iso")==["200"] and R_["iso"].info.text()=="Follows the film","ISO from the film"); R_["film"].put("Kodak Portra 400"); ok(t("iso")==["400"],"changes with the film"); R_["film"].put("My own film"); ok(t("iso")==[""],"unknown film: cleared"); R_["film"].put("Lucky C200"); R_["aperture"].put("2.8"); ok(t(*X)==["200","2.8","1/60"] or t("aperture")==["2.8"],"own aperture wins")
sel(1); R_["iso"].put("800"); R_["film"].put("Kodak Gold 200"); ok(t("iso")==["800"],"own ISO wins"); sel(0); R_["shutter"].revert(); ok(t("shutter")==["1/60"],"undo keeps the scan's shutter speed"); w.apply(); ok(g(0,*X)==["200","f/2.8","1/60"] and g(1,*X)==["800","f/2.8",None],"written "+str((g(0,*X),g(1,*X)))); ok(g(0,"keywords")==["Minolta XD-5, Film, Lucky, Lucky 200"],str(g(0,"keywords")))
sel(0); R_["film"].put("Kodak Gold 200"); ok(t("iso")==["200"],"same speed"); R_["film"].put("Kodak Portra 160"); ok(t("iso")==["160"],"new film on a finished photo"); R_["iso"].revert(); ok(t("iso")==["200"],"undo leaves the ISO"); w.apply(); ok(g(0,"iso","keywords")==["200","Minolta XD-5, Film, Kodak, Portra 160"],"brand and name replaced: "+str(g(0,"iso","keywords"))); R_["film"].toggle.click(); w.apply(); ok(g(0,"keywords")==["Minolta XD-5"],"film removed: film tags too "+str(g(0,"keywords")))
sel(2); R_["camera"].put("Minolta XD-5"); R_["scanner"].put("Sony DSLR-A500"); ok(t(*X)==["","",""] and t("scan_lens")==["DT 30mm F2.8 SAM"],"scanner chosen by hand works the same"); w.revert(); R_["camera"].put("Sony ILCE-7M4"); ok(t(*X)==["100","f/8","1/60"],"digital to digital: kept"); w.revert()
S["iso_from_film"]=False; R_["film"].put("Lucky C200"); ok(t("iso")==[""],"can be turned off"); w.revert(); S["iso_from_film"]=True
# written by 1.6
w.et.run(["-overwrite_original","-XMP-AnalogExif:Film=Lucky C200","-Subject=sea","-Subject=Lucky C200",P[5]]); w.open_folder(W); spin(1.5); sel(5); w.update_old(); ok(g(5,"keywords")==["Sea, Film, Lucky, Lucky 200"],"tags from 1.6 are updated "+str(g(5,"keywords")))
for a,b in (("CineStill 400D",["Film","CineStill","CineStill 400D"]),("Ilford HP5 Plus",["Film","Ilford","HP5"]),("Mystery",["Film","Mystery"])): ok(en.film_tags(a,w.store)==b,str(en.film_tags(a,w.store)))
print("V17 FAILURES:",bad); w.leaving=True; w.close()
