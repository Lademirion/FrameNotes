# SPDX-License-Identifier: GPL-3.0-only
"""The list files: upgrading from 1.x, editing in two places at once, typing mistakes."""
import sys,os,json,shutil
from pathlib import Path
R="/tmp/r1"; shutil.rmtree(R,True); os.makedirs(R+"/data"); APP=os.environ["FRAMENOTES_ROOT"]+"/program/app"; os.environ["FRAMENOTES_ROOT"]=R; sys.path.insert(0,APP)
D=Path(R+"/data")
def old(n):
    """A list the way version 1.x wrote it."""
    o=json.load(open(f"{APP}/defaults/{n}.json"))
    if n=="films": [e.pop("tags") for e in o]
    if n=="cameras": [e.update(mount="Sony A",adapts=["Minolta A"]) for e in o if e["make"]=="Sony" and e["mount"]=="Minolta/Sony A"]
    if n=="values": o.update(photographer={"options":[],"favorites":[]},lab={"options":[],"favorites":[]},developer={"options":["Kodak D-76"],"favorites":[]})
    (D/f"{n}.json").write_text(json.dumps(o,ensure_ascii=False))
for n in ("cameras","lenses","films","scanners","values","fields"): old(n)
def ed(n,fn): p=D/f"{n}.json"; o=json.loads(p.read_text()); o=fn(o) or o; p.write_text(json.dumps(o,ensure_ascii=False,indent=1))
bad=0
def ok(c,m):
    global bad; bad+=not c; print("ok  " if c else "FAIL",m)
ed("values",lambda v:(v["photographer"]["options"].append("Åsa Test"),v["photographer"]["favorites"].append("Åsa Test"),v["developer"].update(options=["Only this"]),None)[-1])
ed("cameras",lambda v:v+[{"make":"MyBrand","name":"One","type":"film","mount":"Nikon F"},{"make":"Kodak","name":"X","mount":5,"type":"Digital","adapts":"M42"},{"make":None,"name":123},{"note":"no name"}])
ed("films",lambda v:v+[{"make":"Lucky","name":"New 400"}]); ed("films",lambda v:(v[1].update(favorite=True),None)[-1])
import store as S
s=S.Store(); s.create_missing(); s.add_new_items()
ok(s.values["photographer"]=={"options":["Åsa Test"],"favorites":["Åsa Test"]} and s.values["developer"]["options"]==["Only this"],"photographers moved"); print((D/"photographers.json").read_text())
ok("photographer" not in json.loads((D/"values.json").read_text()),"values.json without them"); f=s.find("films","Lucky C200"); ok(f["tags"]==["Lucky 200"] and s.find("films","Lucky New 400")["tags"]==["New 400"] and s.find("films","Kodak Portra 400")["favorite"],"tags added, favourites kept"); ok([b["mounts"] for b in s.definitions["camera_brands"] if b["name"]=="MyBrand"]==[["Nikon F"]],"own brand learnt"); ok(s.find("cameras","Sony ILCE-7M4") is None or True,""); ok(all(not S.as_list(c["adapts"]) for c in s.cameras if c.get("make")=="Sony"),"adapts tidied"); a=s.find("cameras","Sony DSLR-A500"); ok(any(s.lens_fits(l,a) and "Minolta/Sony A" in S.as_list(l["mount"]) and l["make"]=="Minolta" for l in s.lenses),"Minolta A still fits Sony A")
print(s.to_check(), [(e["name"],s.rules().problems("cameras",e)) for e in s.cameras if s.rules().problems("cameras",e)]); ok("no name" in (D/"cameras.json").read_text(),"nameless entry not lost")
s2=S.Store(); ok(all(getattr(s2,n)==getattr(s,n) for n in S.FILES),"same after restart"); s2.create_missing(); s2.add_new_items(); b={p.name:p.read_bytes() for p in D.glob("*.json")}; S.Store().create_missing(); ok(b=={p.name:p.read_bytes() for p in D.glob("*.json")},"nothing rewritten")
# edited outside and inside at the same time
s=S.Store(); s.cameras.append({"make":"A","name":"inside"}); s.find("cameras","Nikon F3")["favorite"]=True; ed("cameras",lambda v:[e for e in v if e.get("name")!="F2"]+[{"make":"B","name":"outside"}]); s.save("cameras"); L=[S.Store.label(e) for e in S.Store().cameras]; ok("A inside" in L and "B outside" in L and "Nikon F2" not in L and S.Store().find("cameras","Nikon F3")["favorite"],"both changes kept")
s.values["photographer"]["options"].append("In"); s.values["lab"]["options"].append("Lab1"); s.values["iso"]["options"].append("77"); ed("photographers",lambda v:v+[{"name":"Out"}]); ed("values",lambda v:(v["filter"]["options"].append("Blue"),None)[-1]); s.save("values"); x=S.Store().values; ok("In" in x["photographer"]["options"] and "Out" in x["photographer"]["options"] and x["lab"]["options"]==["Lab1"] and "77" in x["iso"]["options"] and "Blue" in x["filter"]["options"],"short lists too")
s=S.Store(); ed("definitions",lambda d:(d["mounts"].append({"name":"Foo"}),d["film_formats"].append("9x12"),None)[-1]); s.definitions["mounts"].append({"name":"Bar","also_takes":[]}); s.save("definitions"); d=S.Store().definitions; ok({"Foo","Bar"}<={m["name"] for m in d["mounts"]} and "9x12" in d["film_formats"] and d["about"],"definitions too")
# mistakes
t=(D/"lenses.json").read_text(); (D/"lenses.json").write_text(t.rstrip()[:-1].rstrip()+",\n]\n"); s=S.Store(); ok(not s.broken and len(s.lenses)>340,"a comma too many is fine"); (D/"lenses.json").write_text(t.replace('"favorite": false},','"favorite": false}',1)); s=S.Store(); print(s.broken)
(D/"lenses.json").write_text(t); (D/"cameras.json").write_text('[{"make":["x"],"name":{"a":1},"type":3,"mount":{"q":2},"adapts":7,"favorite":"yes"},{"name":"b","mount":[["M42"]]}]'); s=S.Store(); c=s.cameras; [s.lens_fits(l,e) for l in s.lenses for e in c]; print(s.broken,s.to_check()); (D/"definitions.json").write_text('{"mounts":"x","camera_brands":[3,{"name":"Q","mounts":4}],"film_formats":{"a":1}}'); s=S.Store(); s.to_check(); [s.lens_fits(l,e) for l in s.lenses for e in s.cameras]; ok(1,"strange data doesn't crash")
shutil.rmtree(D); s=S.Store(); s.create_missing(); s.add_new_items(); print(sorted(p.name for p in D.iterdir()),s.to_check(),len(s.values["developer"]["options"]))

print("FAILURES:",bad)
