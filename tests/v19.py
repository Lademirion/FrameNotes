# SPDX-License-Identifier: GPL-3.0-only
"""Keywords in every place other programs look."""
import sys, os, shutil, time
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True)
import main as M, engine as en, fields as fl
W="/tmp/work19"; shutil.rmtree(W,True); os.makedirs(W)
for i in range(1,7): shutil.copy(f"/tmp/samples/Roll12_0{i}.jpg",W)
et=en.ExifTool(); P=[f"{W}/Roll12_0{i}.jpg" for i in range(1,7)]
shutil.copy('/tmp/samples/scan 16bit.tif',W+'/scan.tif'); shutil.copy([f'/tmp/samples/{x}' for x in os.listdir('/tmp/samples') if x.endswith('.png')][0],W+'/x.png')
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
from pathlib import Path
E=lambda f,*a:w.et.run(["-overwrite_original",*a,f]); L=lambda m,t:fl.words_of(m,t); rd=lambda f:w.et.read([f])[f]; SJ,IK,TL,HS="XMP-dc:Subject","IPTC:Keywords","XMP-digiKam:TagsList","XMP-lr:HierarchicalSubject"
def immich(m): return next((L(m,t) for t in (TL,HS,IK) if L(m,t)),[])          # the order in Immich's documentation
E(P[0],"-XMP-dc:Subject=sea","-XMP-dc:Subject=Åre"); E(P[1],"-XMP-dc:Subject=Visby","-XMP-dc:Subject=Places","-XMP-dc:Subject=old","-XMP-lr:HierarchicalSubject=Places|Visby","-XMP-lr:HierarchicalSubject=old","-XMP-digiKam:TagsList=Places/Visby","-IPTC:Keywords=only here"); E(P[2],"-IPTC:Keywords=iptc one","-IPTC:By-line=Bj\u00f6rn","-XPKeywords=win"); E(P[3],"-XMP-digiKam:TagsList=People/Anna")
w.open_folder(W); spin(1.5); R_=w.rows; k=R_["keywords"]; T=lambda:k.text(); at=lambda n:[os.path.basename(x) for x in w.model.files].index(n)
sel(0); k.put(T()+", Göteborg, 日本"); w.apply(); m=rd(P[0]); ok(L(m,SJ)==L(m,IK)==["sea","Åre","Göteborg","日本"] and immich(m)==L(m,SJ) and TL not in m,"both lists the same, letters intact: "+str(L(m,IK))); ok(not any("CodedChar" in x or "RecordVersion" in x for x in w.rows),"no technical fields shown")
R_["film"].put("Lucky C200"); w.apply(); m=rd(P[0]); ok(L(m,IK)[-3:]==["Film","Lucky","Lucky 200"]==L(m,SJ)[-3:],"film tags in both"); R_["film"].put("Kodak Gold 200"); w.apply(); m=rd(P[0]); ok(L(m,IK)==L(m,SJ) and "Lucky" not in L(m,IK),"replaced in both")
sel(1); ok(T()=="Visby, Places, old, only here","a tag that was only in one list is shown: "+T()); k.put("Visby, Places, new"); w.apply(); m=rd(P[1]); ok(L(m,HS)==["Places|Visby","new"] and L(m,TL)==["Places/Visby","new"] and L(m,SJ)==L(m,IK)==["Visby","Places","new"],"Lightroom and digiKam lists in step, branches kept: "+str((L(m,HS),L(m,TL))))
sel(2); k.put("iptc one, Malmö"); w.apply(); m=rd(P[2]); ok(L(m,IK)==["iptc one","Malmö"] and m.get("IPTC:By-line")=="Björn" and m.get("EXIF:XPKeywords")=="iptc one;Malmö","older alphabet converted: "+str((m.get("IPTC:By-line"),m.get("EXIF:XPKeywords")))); sel(3); ok(T()=="People, Anna","only digiKam tags: "+T())
long="Minolta MD Zoom Rokkor-X Macro 35-105mm f/3.5-4.5 with a very long name indeed"; sel(4); k.put(long); r=w.apply(); m=rd(P[4]); ok(r and L(m,IK)==[long]==L(m,SJ),"long lens names aren't cut off"); k.put(""); w.apply(); m=rd(P[4]); ok(not L(m,IK) and not L(m,SJ),"removed from both")
for n in ("scan.tif","x.png"): sel(at(n)); k.put("a, ö"); q=[]; M.say=lambda *a:q.append(a[2]); r=w.apply(); m=rd(f"{W}/{n}"); ok(r and not q and L(m,IK)==L(m,SJ)==["a","ö"],n+" "+str(q))
# photos from 1.8: tags in one place only
E(P[5],"-XMP-dc:Subject=one","-XMP-dc:Subject=two"); w.open_folder(W); spin(1.5); ok(immich(rd(P[5]))==[],"1.8: nothing for Immich"); sel(at("Roll12_06.jpg")); w.update_old(); m=rd(P[5]); ok(immich(m)==["one","two"]==L(m,SJ),"brought up to date"); q=[]; w.update_old(); ok("already" in q[-1],"second time: nothing to do")
# raw files
raw=W+"/z.arw"; shutil.copy(W+"/scan.tif",raw); E(raw.replace(".arw",".arw"),"-IPTC:all=","-XMP:all="); h=Path(raw).read_bytes(); w.open_folder(W); spin(1.5); sel(at("z.arw")); k.put("raw, Umeå"); r=w.apply(); x=str(en.sidecar(raw)); m=w.et.read([raw])[raw]["_side"]; ok(r and immich(m)==["raw","Umeå"]==L(m,SJ) and Path(raw).read_bytes()==h,"raw: "+os.path.basename(x)+" "+str(immich(m))); k.put("raw"); w.apply(); m=w.et.read([raw])[raw]["_side"]; ok(L(m,TL)==L(m,SJ)==["raw"],"raw, changed"); E(x,"-XMP-digiKam:TagsList="); w.open_folder(W); spin(1.5); sel(at("z.arw")); w.update_old(); ok(L(w.et.read([raw])[raw]["_side"],TL)==["raw"],"raw from 1.8 brought up to date")
# Photoshop's checksum
E(P[4],"-IPTC:Keywords=x","-XMP-dc:Subject=x","-Photoshop:IPTCDigest=new"); a=rd(P[4]).get("Photoshop:IPTCDigest"); w.open_folder(W); spin(1.5); sel(at("Roll12_05.jpg")); k.put("x, y"); w.apply(); c=w.et.run(["-s3","-Photoshop:IPTCDigest","-CurrentIPTCDigest",P[4]]).split(); ok(len(c)==2 and c[0]==c[1]!=a,"Photoshop's checksum follows")
print("V19 FAILURES:",bad); w.leaving=True; w.close()
