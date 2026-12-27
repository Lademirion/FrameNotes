# SPDX-License-Identifier: GPL-3.0-only
"""Film tags in the fields, other stocks' tags, favourites with headings."""
import sys, os, shutil, time
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True); import json as js; os.makedirs(R+"/data",exist_ok=True); open(R+"/data/fields.json","w").write(js.dumps([{**e,"show":True} for e in js.load(open(R+"/program/app/defaults/fields.json"))]))      # every field, also the ones that start out hidden
import main as M, engine as en, fields as fl
W="/tmp/work18"; shutil.rmtree(W,True); os.makedirs(W)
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
w.et.run(["-overwrite_original","-Subject=sea","-Subject=Film","-Subject=Kodak","-Subject=Portra 400","-Subject=KodakGold200","-Subject=Ilford HP5 Plus","-Subject=lucky day",P[0]]); w.et.run(["-overwrite_original","-Make=Rollei","-Model=35 S","-Subject=Rollei","-Subject=Fuji",P[1]])
w.open_folder(W); spin(1.5); R_=w.rows; k=R_["keywords"]; T=lambda:k.text()
sel(0); R_["film"].put("Lucky C200"); ok(T()=="sea, Film, lucky day, Lucky, Lucky 200" and k.pending,"seen at once, other stocks' tags gone: "+T()); ok(R_["film"].info.text()=="Tags: Film, Lucky, Lucky 200" and not R_["film"].info.isHidden(),R_["film"].info.text()); spin(.5); w.grab().save("/tmp/q1.png")
R_["film"].put("CineStill 400D"); ok(T()=="sea, Film, lucky day, CineStill, CineStill 400D","another stock: "+T()); k.put(T()+", harbour"); R_["film"].put("Kodak Gold 200"); ok(T()=="sea, Film, lucky day, harbour, Kodak, Gold 200","own words stay: "+T()); k.put("sea, Gold 200"); w.apply(); ok(g(0,"keywords")==["sea, Gold 200"],"what you see is what is written "+str(g(0,"keywords")))
sel(1); R_["film"].put("Kodak Portra 400"); ok(T()=="Rollei, Fuji, Film, Kodak, Portra 400","the camera's own brand stays: "+T()); k.revert(); ok(T()=="Rollei, Fuji" and not k.pending,"undo leaves the tags alone"); w.apply(); ok(g(1,"film","keywords")==["Kodak Portra 400","Rollei, Fuji"],"and nothing is added behind your back"); R_["film"].put("Rollei RPX 400"); ok("Rollei" in T() and "Rollei RPX 400" in T(),T()); w.revert()
sel(2); R_["film"].put("My own film"); ok(T().endswith("Film, My own film"),"a stock that isn't in the list: "+T()); R_["film"].toggle.click(); ok("Film" not in T(),"film off: tags off "+repr(T())); w.revert()
sel(3,4); R_["film"].put("Lucky C200"); ok(w.changes()[P[3]]["keywords"].endswith("Lucky 200") and w.changes()[P[4]]["keywords"].endswith("Lucky 200"),"several photos"); w.revert()
sel(); R_["film"].put("Lucky C200"); R_["keywords"].put("beach"); sel(5); ok(T()=="beach, Film, Lucky, Lucky 200","filled in before selecting: "+T()); w.revert(); S["tags_from_data"]=False; w.worked_out={}; R_["film"].put("Lucky C200"); ok(T()=="" and R_["film"].info.isHidden(),"can be turned off"); w.revert(); S["tags_from_data"]=True; w.worked_out={}
w.store.presets["P"]={"film":"Lucky C200","keywords":"trip"}; w.use_preset("P"); ok(T()=="trip, Film, Lucky, Lucky 200","with a preset: "+T()); w.revert(); S["tags_template"]="#ISO#, #FILM#"; w.worked_out={}; R_["iso"].put("abc"); ok(R_["iso"].problem(),"half-typed value is no crash"); w.revert(); S["tags_template"]="#CAMERA#, #LENS#, #FILM#"
# favourites
for x in ("CineStill 400D","Kodak Gold 200","Kodak Portra 400","Lucky SHD 100"): w.star(R_["film"].f,x)
for x in ("Minolta XD-5","Nikon F3","Sony DSLR-A500"): w.star(R_["camera"].f,x)
def rows(): l=w_p().list; return [(l.item(i).data(M.Qt.UserRole+1) or "",l.item(i).text()) for i in range(l.count())]
w_p=lambda:cur[0]; cur=[None]
def show(k): w.show_list(R_[k]); cur[0]=R_[k].picker; spin(.15); return rows()
L=show("film"); ok(L[:8]==[("part","Favourites"),("head","CineStill"),("","CineStill 400D"),("head","Kodak"),("","Kodak Portra 400"),("","Kodak Gold 200"),("head","Lucky"),("","Lucky SHD 100")] and L[8]==("part","All film stocks") and L[9][0]=="head",str(L[:10])); w_p().grab().save("/tmp/q2.png"); ok(w_p().more.isHidden(),"no extra button"); w_p().close()
S["only_favourites"]=True; L=show("film"); ok(len(L)==8 and not w_p().more.isHidden(),"only favourites"); w_p().grab().save("/tmp/q3.png"); w_p().search.setText("hp5"); spin(.1); ok(("","Ilford HP5 Plus") in rows() and w_p().more.isHidden(),"searching finds everything"); w_p().search.setText(""); ok(len(rows())==8,"back to favourites"); w_p().more.click(); ok(len(rows())>100,"show the whole list"); w_p().close()
L=show("camera"); ok([x for a,x in L if a=="head"]==["Minolta","Nikon","Sony"],"cameras: "+str(L)); w_p().close(); ok(len(show("lens"))>20 and w_p().more.isHidden(),"no favourites yet: the whole list"); w_p().close(); L=show("developer"); w_p().close(); d=L[1 if L[0][0] else 0][1]; w.star(R_["developer"].f,d); L=show("developer"); ok(L==[("part","Favourites"),("",d)],"other lists too: "+str(L)); w_p().close()
S["only_favourites"]=False; R_["camera"].put("Leica M6"); L=show("lens"); print("    ",[x for x in L if x[0]][:8]); w_p().grab().save("/tmp/q4.png"); w_p().close(); w.revert()
import dialogs as D; a=D.About(w,"13"); a.grab().save("/tmp/q5.png"); ok(any(l.text()=="Concept and project management" for l in a.findChildren(M.QLabel)),"credits")
# speed with many photos
import time as tm, cProfile, pstats; ms={f"/x/{i}.jpg":dict(w.meta[P[0]]) for i in range(400)}; w.meta.update(ms); w.shown=list(ms); R_["film"].typed("Kodak Gold 200"); a=tm.time(); R_["film"].typed("Lucky C200"); b=tm.time()-a; pr=cProfile.Profile(); pr.runcall(R_["film"].typed,"Kodak Gold 200");  ok(b<1.0,f"400 photos: {b:.2f} s per change"); w.drafts={}; w.shown=[]
print("V18 FAILURES:",bad); w.leaving=True; w.close()
