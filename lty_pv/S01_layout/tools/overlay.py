"""overlay.py RENDER PLATE OUT  -> plate with the white-model edges drawn on top (red) + 50% mix below."""
import sys, numpy as np, cv2
r = cv2.imread(sys.argv[1]); p = cv2.imread(sys.argv[2]); r = cv2.resize(r, (p.shape[1], p.shape[0]), interpolation=cv2.INTER_AREA)
e = cv2.Canny(cv2.cvtColor(r, cv2.COLOR_BGR2GRAY), 25, 60)
e = cv2.dilate(e, np.ones((2, 2), np.uint8))
top = p.copy(); top[e > 0] = (40, 40, 255)
mix = cv2.addWeighted(p, 0.5, r, 0.5, 0)
out = np.vstack([top, mix]) if '--stack' in sys.argv else top
cv2.imwrite(sys.argv[3], out)
