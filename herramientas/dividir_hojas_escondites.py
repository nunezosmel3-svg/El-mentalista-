import numpy as np, os
from PIL import Image
from scipy import ndimage as ndi
A="RUTA/A/LAS/HOJAS/"   # carpeta con las hojas originales (PNG con fondo transparente)
ids="bca8fe8f d03bab5c 8c7b5bfc b9a5eb34 480cddc9 29a27325 30fa784e b920431d aa7ae2a5 fc3549ab 85bbc7f2 c809c8be cc382441 50de75c5 5371e154 37ad0af3".split()
NOM="locker radiador ladrillos cajas_apiladas caja_electrica libro_hueco fichero globo reloj_pie campana nevera tabla_periodica centrifuga frasco balanza botiquin".split()
OUT="/home/claude/proyecto/prototipo juego (el mentalista)/assets/03_escenografia/escondites"
def limpiar(a):
    al=a[...,3].copy()
    al[al<40]=0
    lab,n=ndi.label(al>0,structure=np.ones((3,3)))
    if n>1:
        sz=ndi.sum(np.ones_like(al),lab,range(1,n+1))
        keep=[k+1 for k,s in enumerate(sz) if s>=60]
        al=np.where(np.isin(lab,keep),al,0)
    # rellenar huecos internos pequeños de alfa y alfa duro (pixel-art)
    al=np.where(al>0,255,0).astype(np.uint8)
    a=a.copy(); a[...,3]=al; a[al==0,:3]=0
    return a
def bbox(m):
    ys,xs=np.where(m); return xs.min(),xs.max()+1,ys.min(),ys.max()+1
res=[]
for nom,i in zip(NOM,ids):
    a=limpiar(np.array(Image.open(A+i+"-image.png").convert("RGBA")))
    m=a[...,3]>0
    col=m.sum(0)
    # hueco vacio mas ancho entre 30% y 70%
    best=None;run=0;start=0
    for x in range(int(1024*.30),int(1024*.70)):
        if col[x]==0:
            if run==0:start=x
            run+=1
            if best is None or run>best[1]:best=(start,run)
        else:run=0
    if best is None:
        # sin hueco limpio: columna con minimo de pixeles
        xm=int(1024*.30)+int(np.argmin(col[int(1024*.30):int(1024*.70)])); cut=xm
        print(nom,"SIN HUECO, corte en",cut,"min col",col[cut])
    else: cut=best[0]+best[1]//2; print(nom,"hueco",best,"corte",cut)
    L=a.copy(); L[:,cut:,3]=0
    R=a.copy(); R[:,:cut,3]=0
    xl0,xl1,yl0,yl1=bbox(L[...,3]>0); xr0,xr1,yr0,yr1=bbox(R[...,3]>0)
    # desplazamiento R->L por correlacion de mascaras (cuerpo principal)
    ml=(L[yl0:yl1,xl0:xl1,3]>0).astype(float); mr=(R[yr0:yr1,xr0:xr1,3]>0).astype(float)
    best=(-1,0,0)
    for dy in range(-30,31,2):
        for dx in range(-60,61,2):
            # alinear mr desplazado (dx,dy) respecto a ml, comparar solapamiento IoU
            H=max(ml.shape[0],mr.shape[0])+80; W=max(ml.shape[1],mr.shape[1])+160
            c1=np.zeros((H,W)); c2=np.zeros((H,W))
            c1[40:40+ml.shape[0],80:80+ml.shape[1]]=ml
            y2=40+dy; x2=80+dx
            if y2<0 or x2<0 or y2+mr.shape[0]>H or x2+mr.shape[1]>W: continue
            c2[y2:y2+mr.shape[0],x2:x2+mr.shape[1]]=mr
            iou=(c1*c2).sum()/max(1,(c1+c2>0).sum())
            if iou>best[0]:best=(iou,dx,dy)
    iou,dx,dy=best
    if iou<0.6:
        # tapa/abertura hacia arriba: alinear por la base (filas inferiores)
        def base_cx(M,y0,y1):
            fr=M[max(y0,y1-int((y1-y0)*0.12)):y1]
            xs=np.where(fr.any(0))[0]; return (xs.min()+xs.max())/2
        bl_=base_cx(L[...,3]>0,yl0,yl1); br_=base_cx(R[...,3]>0,yr0,yr1)
        dx=int(round((br_-xr0)-(bl_-xl0)))*-1+0
        dx=int(round((bl_-xl0)-(br_-xr0))); dy=(yl1-yl0)-(yr1-yr0)
        dx=-dx if False else dx
        print("   base-align dx",dx,"dy",dy)
    # coordenadas: R se alinea a L con offset (ox,oy) en que R[yr0,xr0] -> L-coords
    ox=xl0+dx-(0); oy=yl0+dy
    res.append((nom,L,R,(xl0,xl1,yl0,yl1),(xr0,xr1,yr0,yr1),ox,oy,iou))
    print("   IoU %.2f dx %d dy %d"%(iou,dx,dy))
os.makedirs(OUT,exist_ok=True)
for nom,L,R,bl,br,ox,oy,iou in res:
    xl0,xl1,yl0,yl1=bl; xr0,xr1,yr0,yr1=br
    # posicion de R en coords de L: R_pix(x,y) -> (x - xr0 + ox, y - yr0 + oy)
    sx=ox-xr0; sy=oy-yr0
    # union
    ux0=min(xl0,xr0+sx); ux1=max(xl1,xr1+sx); uy0=min(yl0,yr0+sy); uy1=max(yl1,yr1+sy)
    cx=(xl0+xl1)/2
    half=int(np.ceil(max(cx-ux0,ux1-cx)))+2
    Wc=2*half; Hc=int(uy1-uy0)
    def pon(src,off_x,off_y):
        cv=np.zeros((Hc,Wc,4),np.uint8)
        ys,xs=np.where(src[...,3]>0)
        X=xs+off_x-int(round(cx))+half; Y=ys+off_y-uy0
        ok=(X>=0)&(X<Wc)&(Y>=0)&(Y<Hc)
        cv[Y[ok],X[ok]]=src[ys[ok],xs[ok]]
        return cv
    cl=pon(L,0,0); ab=pon(R,sx,sy)
    Image.fromarray(cl).save(f"{OUT}/esc_{nom}_cerrado.png",optimize=True)
    Image.fromarray(ab).save(f"{OUT}/esc_{nom}_abierto.png",optimize=True)
    print(nom,(Wc,Hc))
