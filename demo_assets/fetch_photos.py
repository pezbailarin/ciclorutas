"""Fetch product photos at image build time; never from a visitor's browser."""
from pathlib import Path
from urllib.request import Request, urlopen
from io import BytesIO
from PIL import Image, ImageChops
root=Path(__file__).parent
sources={
 'trek.jpg':'https://www.balfesbikes.co.uk/images/products/C/Ch/CheckpointALR5_22_35172_A_Primary-2.jpg?bgcolor=ffffff&format=webp&height=1998&mode=pad&quality=85&width=1998',
 'allez.jpg':'https://assets.specialized.com/i/specialized/94622-72_ALLEZ-E5-FLORED-TARBLK_HERO-SQUARE?%24scom-plp-product-image-square%24=&fmt=webp',
}
for name,url in sources.items():
 if (root/name).exists(): continue
 try:
  with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=15) as r: raw=r.read(8*1024*1024+1)
  if len(raw)>8*1024*1024: raise ValueError('Imagen demasiado grande')
  with Image.open(BytesIO(raw)) as im:
   im=im.convert('RGB'); im.thumbnail((800,600)); im.save(root/name,'JPEG',quality=84)
  print('Foto demo disponible:',name)
 except Exception as exc:
  print('AVISO: foto demo no disponible:',name,exc)
