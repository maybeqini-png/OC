import sys; sys.path.insert(0, 'project'); from fal import run
P = ("Image 1 is the exact shot layout (1920x1080, colour-blocked 3D blockout). Image 2 is the approved drawing of the character (Luo Tianyi) - copy her "
 "face, hair, headset, hair rings, flower ornament, beads, uniform, line style and colours exactly from image 2; image 3 is her turnaround for any detail "
 "not visible in image 2. Redraw image 1 as a finished Japanese TV anime cel frame of this character. Keep the camera framing of image 1 EXACTLY: same "
 "head size and screen position (head centred at about 30% of the width; the top of the hair rings at about 38% from the top; her chin at about 60% from "
 "the top), the frame cuts across her chest at the bottom edge, and the whole right side and the top of the frame are empty. Same pose as image 1: body "
 "turned about 20 degrees toward screen right, head turned further right in two-thirds profile, looking right and slightly upward, calm, lips closed. "
 "Her right arm (screen left) goes down and forward toward the bottom-left edge of the frame because her hand holds an umbrella handle below the frame - "
 "do not draw the hand, the umbrella or any prop. Cool overcast rainy daylight, soft key from the upper right, cool grey-blue shadow tone on the "
 "screen-left side of her face, neck and hair, one hard-edged shadow tone, flat colours, clean even line art. Background: one flat solid chroma-green "
 "colour (#00B140) everywhere outside the character. No rain, no text.")
run('fal-ai/nano-banana-pro/edit', {'prompt': P, 'image_urls': ['@gen/guide_flat_S01.png', '@gen/nbpro.png', '@gen/T04_turnaround.png'],
    'aspect_ratio': '16:9', 'resolution': '2K', 'num_images': 2, 'output_format': 'png'}, 'gen/nbpro_framed.png', quote_usd=0.30, note='S01 framing pass')
