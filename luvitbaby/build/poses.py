import naiv5 as N, sys
S='../art/gen'
C=("1girl, solo, cat girl, {{blue hair}}, dark blue cat ears with pink inner ears, very long hair, blue hair, dark blue hair, messy bangs, hair between eyes, "
   "small light blue cat face hair clip, blue eyes, white headphones, round white ear cups with blue cat silhouette, "
   "black sweater, navy sailor collar with light blue stripes, light blue striped cuffs, sleeves past wrists")
NEG=N.NEG
ST="pastel blue, white background, soft lighting, clean lineart, anime illustration, moe, masterpiece, best quality, very aesthetic"
jobs={
 'p_flustered':('upper body, hands on own cheeks, flustered, blush, wavy mouth, surprised, looking at viewer',52012,832,1216),
 'p_hug':('upper body, hugging white plush cat toy with blue bone pattern tightly, closed eyes, happy, blush, smile, head tilt, cheek on plush',52013,832,1216),
 'p_shh':('upper body, index finger on own lips, shushing, one eye closed, smug smile, looking at viewer, head tilt',52014,832,1216),
 'p_reach':('upper body, reaching towards viewer, outstretched hand, foreshortening, gentle smile, looking at viewer, blush',52015,832,1216),
 'p_hide':('upper body, hiding face behind white plush cat toy, only eyes visible, shy, blush, looking away',52016,832,1216),
 'p_lieup':('lying on back, on bed, from above, hair spread on pillow, looking at viewer, soft smile, hugging white plush cat toy',52017,1216,832),
 'p_wave':('upper body, waving, open hand, cheerful smile, open mouth, looking at viewer, head tilt',52018,832,1216),
}
for n in sys.argv[1:]:
    p,s,w,h=jobs[n]
    N.run('generate', f'{p}, {C}, {ST}', f'{S}/{n}.png',w,h,seed=s,negative=NEG)
