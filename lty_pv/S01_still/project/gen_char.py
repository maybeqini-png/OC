"""Generate the S01 Luo Tianyi drawing from the colour-blocked 3D pose guide + the latest turnaround (fal)."""
import sys, json, threading
sys.path.insert(0, 'project'); from fal import run
G, T = '@gen/guide_flat_S01.png', '@gen/T04_turnaround.png'
BASE = ("Image 1 is a colour-blocked 3D pose blockout of one film shot (1920x1080). Image 2 is the official character turnaround of Luo Tianyi "
 "(school-uniform version). Draw Luo Tianyi from image 2 in EXACTLY the pose, camera angle, framing, screen position and scale of the blockout in image 1: "
 "a bust shot cut below the chest, her head on the left third of the frame, her body turned about 20 degrees toward screen right, her head turned further "
 "to the right in a two-thirds profile, looking to the right and slightly upward, calm gentle expression, lips closed. "
 "Keep every design detail from image 2: lavender-grey bob with strands between the eyes, the two looped hair rings on top of her head with the small "
 "cyan-and-white flower ornament between them, white bead clusters where the long twin tails start behind the ears, black headset with cyan triangle "
 "on the ear cups and a thin microphone boom ending in a cyan tip in front of her mouth on her right side, green eyes, cream short-sleeve sailor top with "
 "navy collar and white stripe, yellow tie. Her right arm (screen left) hangs down and forward because her hand holds an umbrella handle below the frame; "
 "do not draw the umbrella, the hand or any props. Style: Japanese TV anime cel animation exactly like the turnaround: clean even dark line art, flat "
 "colours, one hard-edged shadow tone, no gradients, no painterly texture, no glow. Lighting: cool overcast rainy daylight, soft key light from the upper "
 "right; the screen-left side of her face, neck and hair is in a cool grey-blue shadow tone; colours slightly cooler and softer than the turnaround but "
 "still clearly lavender hair, green eyes and yellow tie. No rain, no text, no watermark. ")
jobs = [
 ('fal-ai/nano-banana-pro/edit', {'prompt': BASE + 'Background: one flat solid chroma-green colour (#00B140) everywhere outside the character.', 'image_urls': [G, T],
   'aspect_ratio': '16:9', 'resolution': '2K', 'num_images': 2, 'output_format': 'png'}, 'gen/nbpro.png', 0.30),
 ('openai/gpt-image-2.5/sunburst/edit', {'prompt': BASE + 'Background: fully transparent.', 'image_urls': [G, T], 'image_size': {'width': 1920, 'height': 1088},
   'quality': 'high', 'background': 'transparent', 'output_format': 'png', 'num_images': 1}, 'gen/gpt25.png', 0.25),
 ('bytedance/seedream/v5.5/edit', {'prompt': BASE + 'Background: fully transparent.', 'image_urls': [G, T], 'image_size': {'width': 1920, 'height': 1080},
   'background': 'transparent', 'output_format': 'png', 'num_images': 2}, 'gen/seedream55.png', 0.11),
]
def go(e, i, o, q):
    try: run(e, i, o, quote_usd=q, note='S01 still character bake-off')
    except Exception as ex: print('FAILED', e, str(ex)[:400])
ths = [threading.Thread(target=go, args=j) for j in jobs]
[t.start() for t in ths]; [t.join() for t in ths]
