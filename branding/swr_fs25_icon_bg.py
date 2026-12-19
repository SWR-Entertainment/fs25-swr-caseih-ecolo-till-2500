"""SWR Entertainment FS25 mod icon background generator.
Usage: python swr_fs25_icon_bg.py [item.png] [out_icon.dds]
Without args: writes swr_fs25_icon_bg.png (512x512 background only).
With an item render (transparent PNG): composites it centered with a soft ground shadow
and saves a 512x512 DXT1 .dds (the format most FS25 mod icons use)."""
import sys
from PIL import Image, ImageFilter, ImageDraw, ImageChops
S=512
def background():
    bg=Image.new('RGB',(S,S),(38,38,40))
    v=Image.new('L',(S,S),0); d=ImageDraw.Draw(v)
    for r in range(S,0,-4):
        c=int(30*(1-r/S)); d.ellipse((S/2-r*0.9,S/2-r*0.9,S/2+r*0.9,S/2+r*0.9),fill=c)
    bg=ImageChops.add(bg,Image.merge('RGB',[v,v,v]))
    pat=Image.new('L',(S,S),0); pd=ImageDraw.Draw(pat)
    for i in range(-S,2*S,22):
        pd.line([(i,0),(i+S,S)],fill=10,width=1); pd.line([(i,S),(i+S,0)],fill=6,width=1)
    noise=Image.effect_noise((S,S),18).point(lambda p:int((p-128)*0.12)+8)
    bg=ImageChops.add(bg,Image.merge('RGB',[pat]*3)); bg=ImageChops.add(bg,Image.merge('RGB',[noise]*3),offset=-8)
    return bg
def icon(item_png,out):
    bg=background(); src=Image.open(item_png).convert('RGBA'); it=src.crop(src.getbbox())
    sc=0.86*S/max(it.size); it=it.resize((int(it.width*sc),int(it.height*sc)),Image.LANCZOS)
    x=(S-it.width)//2; y=(S-it.height)//2+10; h=it.height
    low=it.split()[3].crop((0,int(h*0.55),it.width,h)).resize((it.width,int(h*0.18)))
    sh=Image.new('L',(S,S),0); sh.paste(low,(x,y+h-int(h*0.14)))
    sh=sh.filter(ImageFilter.GaussianBlur(10)).point(lambda p:int(p*0.6))
    bg=Image.composite(Image.new('RGB',(S,S),(10,10,10)),bg,sh)
    o=bg.convert('RGBA'); o.alpha_composite(it,(x,y)); o.convert('RGB').save(out,pixel_format='DXT1') if out.endswith('.dds') else o.convert('RGB').save(out)
if __name__=='__main__':
    if len(sys.argv)>=3: icon(sys.argv[1],sys.argv[2])
    else: background().save('swr_fs25_icon_bg.png')
