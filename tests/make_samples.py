# SPDX-License-Identifier: GPL-3.0-only
import sys, numpy as np, tifffile; from PIL import Image, ImageCms
from pathlib import Path
D=Path(sys.argv[1]); D.mkdir(parents=True,exist_ok=True); rng=np.random.default_rng(1)
def pic(h,w,hue):
    y,x=np.mgrid[0:h,0:w].astype("f4"); y/=h; x/=w
    a=np.stack([.75-.4*y+.2*hue,.6-.2*y+.1*np.sin(6*x+hue*9),.5+.4*(1-y)-.2*hue],-1)
    hill=.55+.12*np.sin(7*x+hue*20)+.05*np.sin(23*x); m=y>hill; a[m]=np.array([.2+.2*hue,.3,.2])*(1.3-y[m])[:,None]
    a+= rng.normal(0,.02,a.shape); return a.clip(0,1)
srgb=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
for i in range(1,9):
    a=pic(800,1200,i/9); Image.fromarray((a*255).astype("u1")).save(D/f"Roll12_{i:02}.jpg",quality=92,icc_profile=srgb)
a16=(pic(1600,2400,.3)*65535).astype("u2")
tifffile.imwrite(D/"scan 16bit.tif",a16,photometric="rgb",resolution=(4000,4000),resolutionunit=2,iccprofile=srgb)
tifffile.imwrite(D/"scan LZW.tif",a16,photometric="rgb",compression="lzw" if 0 else "zlib",predictor=True,rowsperstrip=32)
ir=(rng.random((1600,2400,1))*3000).astype("u2"); tifffile.imwrite(D/"scan infrared.tif",np.concatenate([a16,ir],-1),photometric="rgb",extrasamples=["unspecified"])
tifffile.imwrite(D/"scan BW 16bit.tif",a16[...,1],photometric="minisblack")
with tifffile.TiffWriter(D/"scan two pages.tif") as t: t.write(a16,photometric="rgb"); t.write(ir[...,0],photometric="minisblack")
tifffile.imwrite(D/"scan big-endian.tif",a16,photometric="rgb",byteorder=">")
Image.fromarray((pic(1000,1000,.8)*255).astype("u1")).save(D/"Åäö halvformat.png",dpi=(300,300))
(D/"broken.jpg").write_bytes(b"not really a jpeg"); (D/"notes.txt").write_text("x")
