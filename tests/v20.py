# SPDX-License-Identifier: GPL-3.0-only
"""A film stock alone also moves the digital camera to Scanner."""
import sys, os, shutil, time
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True)
import main as M, engine as en, fields as fl
W="/tmp/work20"; shutil.rmtree(W,True); os.makedirs(W)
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
A=("camera","lens","scanner","scan_lens","iso","aperture","shutter"); w.open_folder(W); spin(1.5); R_=w.rows; t=lambda *k:[R_[x].text() for x in (k or A)]; Z=["","","Sony DSLR-A500","DT 30mm F2.8 SAM"]
sel(0,1); w.film_anyway(); spin(.1); R_["film"].put("Lucky C200"); ok(t()==Z+["200","",""] and R_["camera"].pending and R_["lens"].pending,"film stock alone moves everything: "+str(t())); ok("Scanner" in R_["camera"].info.text() and not R_["camera"].info.isHidden(),"says where it went"); spin(.6); w.grab().save("/tmp/r1.png")
ok(R_["film"].edit.isEnabled() and R_["scan_lens"].edit.isEnabled(),"film fields stay usable"); sel(2); ok(t("camera","scanner")==["SONY DSLR-A500",""],"other photos untouched"); sel(0); R_["camera"].put("Minolta XD-5"); R_["lens"].put("Minolta MD 50mm f/1.7"); ok(t()[:4]==["Minolta XD-5","Minolta MD 50mm f/1.7"]+Z[2:],"then the film camera: "+str(t()[:4]))
sel(1); R_["camera"].revert(); ok(t("camera")==["SONY DSLR-A500"],"undo arrow keeps the camera"); R_["film"].revert(); ok(t()==["SONY DSLR-A500","DT 30mm F2.8 SAM","","","100","f/8","1/60"] and not w.waiting(P[1]),"undoing the film undoes it all "+str(t())); R_["film"].put("Lucky C200"); w.apply(); ok(g(0,*A)==["Minolta XD-5","Minolta MD 50mm f/1.7"]+Z[2:]+["200",None,None] and g(1,*A)==[None,None]+Z[2:]+["200",None,None],"written "+str((g(0,*A),g(1,*A)))); print("   ",g(1,"keywords","focal","description"))
sel(1); R_["camera"].put("Nikon F3"); ok(t("scanner")==["Sony DSLR-A500"] and not R_["scanner"].pending,"film camera later: scanner stays"); w.revert()
sel(3); R_["film"].put("Lucky C200"); ok(t("camera","scanner")==["SONY XYZ-9",""],"a camera that isn't in the list stays, it may be a film camera"); w.revert(); sel(4); R_["film"].put("Lucky C200"); ok(t("scanner")==[""] and "F2" in t("camera")[0],"a film camera stays"); w.revert()
S["camera_becomes_scanner"]=False; w.worked_out={}; sel(2); R_["film"].put("Lucky C200"); ok(t("camera","scanner")==["SONY DSLR-A500",""],"can be turned off"); w.apply(); S["camera_becomes_scanner"]=True
w.store.presets["P"]={"film":"Kodak Gold 200","camera":"Minolta XD-5"}; sel(2); ok(t("camera","film")==["SONY DSLR-A500","Lucky C200"],"left from before"); w.update_old(); ok(g(2,*A)==[None,None]+Z[2:]+["200",None,None],"earlier edits can be put right "+str(g(2,*A)))
E2=lambda f,*a:w.et.run(["-overwrite_original",*a,f]); E2(P[5],"-ISO=200"); w.open_folder(W); spin(1.5); sel(5); R_["film"].put("Lucky C200"); ok(t("iso","aperture")==["200",""] and not R_["iso"].pending,"scan ISO that equals the film's stays: "+str(t())); w.apply(); ok(g(5,"iso","camera")==["200",None],"also when written")
print("V20 FAILURES:",bad); w.leaving=True; w.close()
