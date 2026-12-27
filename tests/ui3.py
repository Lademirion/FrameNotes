# SPDX-License-Identifier: GPL-3.0-only
import sys, os, shutil, time, threading, http.server, io
from pathlib import Path
R=os.environ["FRAMENOTES_ROOT"]; sys.path.insert(0,R+"/program/app"); shutil.rmtree(R+"/data",True); shutil.copytree(R+"/program/app/defaults",R+"/data")
import main as M, dialogs as D, engine as en, fields as fl, mapview as mv, thumbs
from PySide6.QtCore import Qt, QTimer, QPoint, QPointF, QBuffer
from PySide6.QtGui import QImage, QPainter, QColor

from PySide6.QtCore import QEvent
from PySide6.QtGui import QMouseEvent
hits=[]
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(s):
        hits.append((s.path,s.headers.get("User-Agent")))
        if s.path.startswith("/search"): b=b'[{"display_name":"Slussen, Stockholm","lat":"59.3195","lon":"18.0723"}]'
        else:
            z,x,y=s.path.strip("/").split("/"); im=QImage(256,256,QImage.Format_RGB32); im.fill(QColor("#cfe3cf" if (int(x)+int(y))%2 else "#e9e4d2")); p=QPainter(im); p.drawText(20,130,s.path); p.end(); q=QBuffer(); q.open(QBuffer.WriteOnly); im.save(q,"PNG"); b=bytes(q.data())
        s.send_response(200); s.send_header("Content-Length",str(len(b))); s.end_headers(); s.wfile.write(b)
    def log_message(*a): pass
srv=http.server.ThreadingHTTPServer(("127.0.0.1",0),H); threading.Thread(target=srv.serve_forever,daemon=True).start(); base=f"http://127.0.0.1:{srv.server_port}"
sys.argv=["x"]; app,w=M.start(); bad=0
def spin(s=.3):
    t=time.time()+s
    while time.time()<t: app.processEvents(); time.sleep(.005)
def ok(c,m):
    global bad
    bad+=not c; print("ok  " if c else "FAIL",m)
def click(o,x,y):
    for t in (QEvent.MouseButtonPress,QEvent.MouseButtonRelease): app.sendEvent(o,QMouseEvent(t,QPointF(x,y),o.mapToGlobal(QPointF(x,y)),Qt.LeftButton,Qt.LeftButton if t==QEvent.MouseButtonPress else Qt.NoButton,Qt.NoModifier))
w.store.settings["map_tiles"]=base+"/{z}/{x}/{y}"; mv.SEARCH=base+"/search"
d=mv.MapDialog(w,w.store,""); d.show(); spin(.5); ok(not hits,"map sends nothing before you allow it"); d.grab().save("/tmp/c0.png"); d.allow(); spin(1); ok(len(hits)>4 and b"FrameNotes".decode() in hits[0][1],f"map tiles load ({len(hits)})")
d.q.setText("Slussen"); d.search(); spin(.5); ok(d.hits.count()==1,"place search"); d.hit(d.hits.item(0)); spin(.8); ok(d.value=="59.319500, 18.072300" and d.map.z>=14,"result centres the map")
W_,H_=d.map.width(),d.map.height(); click(d.map,W_/2,H_/2); ok(abs(fl.parse_gps(d.value)[0]-59.3195)<.0002,"click in the centre gives that position: "+d.value); click(d.map,W_/2+256,H_/2); a=fl.parse_gps(d.value); ok(abs(a[1]-18.0723-360/2**d.map.z)<.0002,"click one tile to the right gives the right longitude")
spin(.5); d.grab().save("/tmp/c1.png"); d.pos.setText("https://www.google.com/maps/@48.8584,2.2945,17z"); spin(.3); ok(d.value=="48.858400, 2.294500","Google Maps link"); d.accept()
w.store.settings["map_tiles"]="http://127.0.0.1:9/{z}/{x}/{y}"; d=mv.MapDialog(w,w.store,""); d.show(); spin(1.5); ok("could not be loaded" in d.note.text(),"clear message without internet"); d.reject()
# many + large
B="/tmp/many åäö"; shutil.rmtree(B,True); os.makedirs(B)
for i in range(300): shutil.copy(f"/tmp/samples/Roll12_0{i%8+1}.jpg",f"{B}/IMG_{i:03}.jpg")
t=time.time(); w.open_folder(B); 
while len(w.meta)<300 and time.time()-t<60: spin(.05)
print(f"300 photos: metadata read in {time.time()-t:.1f}s"); w.grid.selectAll(); spin(.2); w.rows["camera"].put("Nikon F3"); w.rows["film"].put("Kodak Portra 400"); w.store.settings["preview_before_writing"]=False
t=time.time(); r=w.apply(); print(f"300 photos written with backup and check in {time.time()-t:.1f}s"); ok(r is True and len(os.listdir(B+"/_originals"))==301,"300 written and backed up")
import subprocess
t=time.time(); j=thumbs.make("/tmp/big/huge.tif"); print(f"324 MB TIFF: thumbnail {time.time()-t:.1f}s")
shutil.rmtree("/tmp/big/_originals",True); w.et.run(["-overwrite_original","-EXIF:ISO=","/tmp/big/huge.tif"]); w.open_folder("/tmp/big"); spin(1.5); w.grid.selectAll(); spin(.2); w.rows["iso"].put("100"); t=time.time(); r=w.apply(); print(f"324 MB TIFF: backup+write+check {time.time()-t:.1f}s"); ok(r is True,"huge TIFF written")
w.close(); print("FAILURES:",bad)
