"""Hero plate: owner's illustration (v14 @28.75 s, de-washed, art/src/hero_close_dw.png) -> Real-ESRGAN animevideov3 x2
-> resized to 2560x1536 (same geometry as every shot was framed for) -> art/final/hero_plate.png. No AI redraw."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))
import upscale
from PIL import Image
B = os.path.dirname(os.path.abspath(__file__))
src = Image.open(os.path.join(B, '..', 'art', 'src', 'hero_close_dw.png')).convert('RGB')
x2 = upscale.upscale(src, 'realesr-animevideov3-x2', 2)
x2.resize((2560, 1536), Image.LANCZOS).save(os.path.join(B, '..', 'art', 'final', 'hero_plate.png'))
