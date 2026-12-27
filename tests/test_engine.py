# SPDX-License-Identifier: GPL-3.0-only
import sys, shutil, hashlib, os, time
from pathlib import Path
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app")
import fields as fl, engine as en, store as st
import pyvips
shutil.rmtree(R+"/data",True); S=st.Store(); W=Path("/tmp/work åäö & x"); shutil.rmtree(W,True); shutil.copytree("/tmp/samples",W)
et=en.ExifTool(["PushPull"]); bad=0
def ok(c,m):
    global bad
    if not c: bad+=1; print("FAIL",m)
def pixels(p):
    h=[]
    n=pyvips.Image.new_from_file(str(p)).get("n-pages") if pyvips.Image.new_from_file(str(p)).get_typeof("n-pages") else 1
    for i in range(n):
        im=pyvips.Image.new_from_file(str(p),**({"page":i} if str(p).endswith("tif") else {})); h.append((im.format,im.bands,hashlib.md5(im.write_to_memory()).hexdigest(), hashlib.md5(im.get("icc-profile-data")).hexdigest() if im.get_typeof("icc-profile-data") else 0))
    return h
files=en.list_images(W,S); print(len(files),[Path(f).name for f in files])
val={"camera":"Nikon F3","lens":"Nikon Nikkor 50mm f/1.4 AI-S","film":"Kodak Portra 400","iso":"800","aperture":"2,8","shutter":"1/125s","date":"1998-07-24 15:30","scanner":"Epson Perfection V600 Photo",
"scan_lens":"Sony FE 90mm f/2.8 Macro G OSS","photographer":"Åsa Öberg","notes":"Rad ett: \"citat\" $x @y #z\\n\nrad två åäö 日本","gps":"-33.8568, 151.2153","title":"Tëst","description":"A view\nof hills","keywords":"film, sommar, åäö","rating":"4","copyright":"© 1998 Åsa",
"credit":"AÖ","focal":"50","focal35":"50","max_aperture":"f/1.4","compensation":"-1/3","program":"Manual","metering":"Spot","flash":"No Flash","light":"Daylight","distance":"3.5","filter":"Yellow","roll":"0012","frame":"7","film_format":"135",
"process":"C-41","developer":"Kodak D-76","dilution":"1+1","dev_time":"9:45","lab":"Lab & Co","scan_software":"VueScan","scan_date":"2026-01-02 10:11:12","source":"Film Scanner","body_serial":"00123","lens_serial":"L-1","owner":"Åsa","software":"x",
"altitude":"-12.5","place":"Opera","city":"Malmö","region":"Skåne","country":"Sverige"}
S.settings["show"]=1
cat=dict(fl.BY_ID); cat["c1"]=fl.custom_field({"id":"c1","label":"Push/pull","tag":"XMP-FrameNotes:PushPull"}); val["c1"]="+1 stop"
ok(set(val)==set(cat),set(cat)^set(val))
metas=et.read(files)
for f in files:
    n=Path(f).name; m=metas[f]
    if n=="broken.jpg":
        try: en.apply_plan(et,en.make_plan(f,m,{"iso":"400"},cat,S),S); ok(0,"broken accepted")
        except st.Problem as e: print("broken.jpg ->",e, m.get("_error"))
        continue
    before=pixels(f); h0=hashlib.md5(Path(f).read_bytes()).hexdigest()
    p=en.make_plan(f,m,val,cat,S); m2,w=en.apply_plan(et,p,S); ok(not w,(n,w))
    for k,v in val.items():
        want=fl.normalise(cat[k],v)
        if k=="description": want+="\n\nGear:\nNikon F3\nNikon Nikkor 50mm f/1.4 AI-S\nKodak Portra 400\nEpson Perfection V600 Photo"
        ok(fl.read(cat[k],m2)==want,(n,k,fl.read(cat[k],m2),want))
    ok(pixels(f)==before,(n,"PIXELS CHANGED")); b=W/"_originals"/n
    ok(hashlib.md5(b.read_bytes()).hexdigest()==h0,(n,"backup differs"))
    ok(not en.make_plan(f,m2,val,cat,S).rows,(n,"not idempotent",[(r.label,r.old,r.new) for r in en.make_plan(f,m2,val,cat,S).rows]))
    # change only one field: everything else identical; backup still the first original
    m3,_=en.apply_plan(et,en.make_plan(f,m2,{"iso":"400"},cat,S),S)
    ok({k for k in set(m2)|set(m3) if m2.get(k)!=m3.get(k)}=={"EXIF:ISO"},(n,"others changed",{k for k in set(m2)|set(m3) if m2.get(k)!=m3.get(k)}))
    ok(hashlib.md5(b.read_bytes()).hexdigest()==h0 and not (W/"_originals"/f"{b.stem} (2){b.suffix}").exists(),(n,"2nd backup"))
    # remove everything
    m4,w=en.apply_plan(et,en.make_plan(f,m3,{k:None for k in val},cat,S),S); ok(not w,(n,w))
    left={k for k in cat if fl.read(cat[k],m4) is not None}; ok(not left,(n,"left",left)); 
    if n in("scan 16bit.tif","Roll12_01.jpg","Åäö halvformat.png"): print(n,"after removing all:",m4)
    ok(pixels(f)==before,(n,"PIXELS CHANGED 2"))
    en.Backups(W,"_originals").restore(f); ok(hashlib.md5(Path(f).read_bytes()).hexdigest()==h0,(n,"restore"))
# stale XMP/IPTC copies are kept in step
f=files[1]; et.run(["-overwrite_original","-XMP-tiff:Make=EPSON","-Make=EPSON","-Model=Perfection V600","-IPTC:Caption-Abstract=old","-ImageDescription=old","-XMP-exif:ISO=100","-ISO=100","-XMP-photoshop:DateCreated=2020:01:01","-IPTC:DateCreated=2020:01:01",f])
m=et.read([f])[f]; p=en.make_plan(f,m,{"camera":"Nikon F3","film":"Ilford HP5 Plus","iso":"400","date":"1999-01-02"},cat,S); ok(p.extra=="EPSON Perfection V600",p.extra)
p=en.make_plan(f,m,{"camera":"Nikon F3","film":"Ilford HP5 Plus","iso":"400","date":"1999-01-02"},cat,S,True); m,_=en.apply_plan(et,p,S); print({k:v for k,v in m.items()})
# scanned with a digital camera: its name and lens can be kept
g=files[2]; et.run(["-overwrite_original","-Make=NIKON CORPORATION","-Model=NIKON Z 6","-LensModel=NIKKOR Z MC 50mm f/2.8",g]); m=et.read([g])[g]
ok(fl.read(cat["camera"],m)=="NIKON Z 6",fl.read(cat["camera"],m)); q={"camera":"Leica M6","lens":"Leica Summicron-M 50mm f/2"}; p=en.make_plan(g,m,q,cat,S); ok(p.extra=="NIKON Z 6" and {r.label for r in p.rows}=={"Camera","Lens"},"offer only, nothing extra by default")
m,_=en.apply_plan(et,en.make_plan(g,m,q,cat,S,True),S); print({k:v for k,v in m.items() if any(x in k for x in("Make","Model","Scanner"))}); ok(fl.read(cat["scanner"],m)=="Nikon Z 6" and m["XMP-AnalogExif:ScannerMaker"]=="Nikon" and fl.read(cat["scan_lens"],m)=="NIKKOR Z MC 50mm f/2.8" and m["EXIF:LensModel"]=="Summicron-M 50mm f/2","camera scan")
ok(not en.make_plan(files[3],{"EXIF:Make":"Nikon","EXIF:Model":"F2"},{"camera":"Nikon F3"},cat,S).extra,"no offer when correcting one film camera to another")
# outside edit -> new backup
time.sleep(.05); et.run(["-overwrite_original","-Artist=other",f]); en.apply_plan(et,en.make_plan(f,et.read([f])[f],{"iso":"200"},cat,S),S); two=W/"_originals"/(Path(f).stem+" (2).jpg"); ok(not two.exists(),"data edited elsewhere: no second copy")
from shutil import copyfile
x=f+".tmp.jpg"; pyvips.Image.new_from_file(f).invert().write_to_file(x); os.replace(x,f); en.apply_plan(et,en.make_plan(f,et.read([f])[f],{"iso":"320"},cat,S),S); ok(two.exists(),"picture changed elsewhere: new copy")
# read-only folder/file, tidy checks
for k,g,b in [("shutter",["1/125","2","0.5","2\"","1/8000 sec"],["B","abc","0","1/0"]),("aperture",["f2.8","F/2,8","1.4"],["x","0"]),("date",["1998-07-24","1998:07:24 15:30","1998/7/4"],["1998","1998-13-01","24/7/1998"]),
 ("gps",["59.3293, 18.0686","59,3293; 18,0686","https://www.google.com/maps/place/X/@59.3,18.1,17z/data=!3m1!4b1!4m6!3d59.32!4d18.07","59°19'45.5\"N 18°04'07.0\"E","https://www.google.com/maps?q=59.3,-18.1","59.3 18.1","https://www.openstreetmap.org/#map=15/59.3/18.0"],["91,10","abc","https://maps.app.goo.gl/abc"]),("iso",["ISO 400","400"],["99999999","-1"]),("compensation",["+1/3","-1 1/3","0","+0.67"],["x"])]:
    for x in g:
        try: print(k,x,"->",fl.normalise(cat[k],x))
        except ValueError as e: ok(0,(k,x,str(e)))
    for x in b:
        try: ok(0,(k,"accepted",x,fl.normalise(cat[k],x)))
        except ValueError as e: pass
print(len(et.writable_tags()),"writable tags"); et.close(); print("FAILURES:",bad)
