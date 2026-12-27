# SPDX-License-Identifier: GPL-3.0-only
"""Digital photos of film: scanner and scanner lens follow, and the film text."""
import sys, os, shutil, time
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True)
import main as M, engine as en, fields as fl
W="/tmp/work15"; shutil.rmtree(W,True); os.makedirs(W)
for i in range(1,7): shutil.copy(f"/tmp/samples/Roll12_0{i}.jpg",W)
et=en.ExifTool(); P=[f"{W}/Roll12_0{i}.jpg" for i in range(1,7)]
et.run(["-overwrite_original","-Make=SONY","-Model=DSLR-A500","-LensModel=DT 30mm F2.8 SAM",*P[:3]]); et.run(["-overwrite_original","-Make=SONY","-Model=XYZ-9",P[3]]); et.run(["-overwrite_original","-Make=Nikon","-Model=F2","-LensModel=Nikkor 50mm",P[4]]); et.close()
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
R_=w.rows; txt=lambda:[R_[k].text() for k in K]
sel(0); ok(note().isVisible() and "Turn on" in note().text(),"digital photo: text is there"); note().click(); spin(.1); ok(note().isVisible() and "Turn off" in note().text() and R_["film"].edit.isEnabled(),"after turning on it says how to turn off"); w.grab().save("/tmp/k1.png"); sel(1); ok(note().isVisible(),"on the next photo too"); note().click(); spin(.1); ok("Turn on" in note().text() and not R_["film"].edit.isEnabled(),"and off again"); sel(4); ok(not note().isVisible(),"not for a film camera")
sel(0,1); R_["camera"].put("Minolta XD-5"); spin(.1); print("   ",txt()); ok(txt()==["Minolta XD-5","","Sony DSLR-A500","DT 30mm F2.8 SAM"] and R_["scanner"].pending and not R_["scanner"].info.isHidden(),"camera and lens move to scanner in the panel"); w.grab().save("/tmp/k2.png")
sel(2); ok(txt()[2]=="","not for other photos"); sel(0); R_["lens"].put("Minolta MD 50mm f/1.7"); ok(txt()[1]=="Minolta MD 50mm f/1.7" and txt()[3]=="DT 30mm F2.8 SAM","own lens is kept"); sel(1); R_["scan_lens"].revert(); ok(R_["scan_lens"].text()=="" and R_["scanner"].pending,"undo arrow leaves one alone"); sel(0); ok(txt()[3]!="","only for that photo"); sel(1); R_["camera"].revert(); ok(txt()==["SONY DSLR-A500","DT 30mm F2.8 SAM","",""],"undoing the camera undoes the rest "+str(txt())); R_["camera"].put("Minolta XD-5"); ok(txt()[3]=="DT 30mm F2.8 SAM","choosing again moves both")
w.apply(); ok(g(0,*K)==["Minolta XD-5","Minolta MD 50mm f/1.7","Sony DSLR-A500","DT 30mm F2.8 SAM"] and g(1,*K)==["Minolta XD-5",None,"Sony DSLR-A500","DT 30mm F2.8 SAM"],"written, preview off: "+str([g(0,*K),g(1,*K)])); print("   ",repr(g(0,"description")))
sel(0); R_["camera"].put("Nikon F3"); ok(txt()[2]=="Sony DSLR-A500" and not R_["scanner"].pending,"changing the film camera later leaves the scanner"); w.revert(); sel(4); R_["camera"].put("Nikon F3"); ok(txt()[2]=="" and txt()[1]=="Nikon Nikkor 50mm" or txt()[2]=="","film to film: nothing moves "+str(txt())); w.revert(); sel(2); R_["camera"].put("Sony ILCE-7M4"); ok(txt()[2]=="" ,"digital to digital: nothing moves"); w.revert()
sel(3); R_["camera"].put("Minolta XD-5"); ok(txt()[2]=="SONY XYZ-9","unknown digital camera moves too"); w.revert(); sel(2); R_["camera"].put("My own film box"); ok(txt()[2]=="Sony DSLR-A500","to a camera that isn't in the list"); w.revert(); R_["camera"].put("Minolta XD-5"); R_["scanner"].put("Epson Perfection V600 Photo"); ok(R_["scanner"].text().startswith("Epson"),"own scanner wins"); w.revert(); S["camera_becomes_scanner"]=False; R_["camera"].put("Minolta XD-5"); ok(txt()[1:]==["DT 30mm F2.8 SAM","",""],"can be turned off"); w.revert_all(); S["camera_becomes_scanner"]=True
w.store.presets["P"]={"camera":"Minolta XD-5","film":"CineStill 400D"}; sel(2); w.use_preset("P"); ok(txt()[2:]==["Sony DSLR-A500","DT 30mm F2.8 SAM"],"with a preset"); w.apply(); ok(g(2,*K)[2:]==["Sony DSLR-A500","DT 30mm F2.8 SAM"] and not w.changes(),"written")
print("V15 FAILURES:",bad); w.leaving=True; w.close()
