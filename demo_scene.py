#!/usr/bin/env python3
# GrowKaz Reference-Match - 10s demo render (pycairo + ffmpeg)
# Output: growkaz_demo.mp4  (1920x1080, 30fps, 300 frames)
import cairo, math, os, subprocess, shutil, random

W, H, FPS, DUR = 1920, 1080, 30, 10
NFR = FPS * DUR                      # 300
OUT = "demo_frames"
random.seed(7)

# ---------- LOCKED PALETTE ----------
C = {
    # courtyard night / evening (reference overrides)
    "wall_lit":   (0x7A/255, 0x56/255, 0x3A/255),
    "wall_fall":  (0x3E/255, 0x2B/255, 0x1E/255),
    "floor_near": (0x3A/255, 0x2A/255, 0x1E/255),
    "floor_far":  (0x24/255, 0x1A/255, 0x12/255),
    "lantern":    (0xFF/255, 0x8A/255, 0x3D/255),
    "diya":       (0xFF/255, 0xAE/255, 0x42/255),
    "tulsi":      (0x3E/255, 0x6B/255, 0x3A/255),
    "cloth":      (0x7A/255, 0x2A/255, 0x2A/255),
    "dust":       (0xF2/255, 0xE3/255, 0xB8/255),
    # characters
    "nik_shirt":  (0x8E/255, 0x3A/255, 0x3A/255),
    "nik_stripe": (0xC9/255, 0x70/255, 0x5A/255),
    "nik_jeans":  (0x2B/255, 0x30/255, 0x40/255),
    "skin":       (0xD9/255, 0xA5/255, 0x79/255),
    "skin_sh":    (0x6E/255, 0x45/255, 0x2B/255),
    "hair":       (0x1A/255, 0x14/255, 0x10/255),
    # dadi
    "saree":      (0xF2/255, 0xEE/255, 0xE6/255),
    "saree_bd":   (0x8B/255, 0x2E/255, 0x2E/255),
    "bindi":      (0xC0/255, 0x39/255, 0x2B/255),
    "glass":      (0x4A/255, 0x37/255, 0x28/255),
    # dadi warm light bg
    "warm_bg":    (0x4A/255, 0x33/255, 0x24/255),
    # kamla night exterior
    "night_amb":  (0x0F/255, 0x17/255, 0x26/255),
    "moon":       (0x3B/255, 0x4C/255, 0x70/255),
    "broom":      (0x7A/255, 0x5A/255, 0x30/255),
    "ink":        (0x14/255, 0x10/255, 0x0E/255),
}

def surf():
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    return s, cairo.Context(s)

def vgrad(cx, x0, y0, x1, y1, c_in, c_out):
    g = cairo.LinearGradient(x0, y0, x1, y1)
    g.add_color_stop_rgb(0, *c_in); g.add_color_stop_rgb(1, *c_out)
    cx.set_source(g)

def ease_out(t):  # easeOutSine
    return math.sin(t * math.pi / 2)

# ---------- POST FX ----------
def vignette(cx, strength=0.62):
    g = cairo.RadialGradient(W/2, H/2, H*0.25, W/2, H/2, W*0.72)
    g.add_color_stop_rgba(0, 0, 0, 0, 0)
    g.add_color_stop_rgba(1, 0, 0, 0, strength)
    cx.set_source(g); cx.paint()

def grain(cx, amt=0.03, step=3):
    cx.set_line_width(1)
    for y in range(0, H, step):
        for x in range(0, W, step):
            v = (random.random() - 0.5) * amt
            cx.set_source_rgba(0.5+v, 0.5+v, 0.5+v, abs(v))
            cx.rectangle(x, y, step, step); cx.fill()

def floor_shadow(cx, x, y, w, op=0.35):
    cx.save(); cx.translate(x, y); cx.scale(1.0, 0.22)
    g = cairo.RadialGradient(0, 0, 0, 0, 0, w)
    g.add_color_stop_rgba(0, 0, 0, 0, op)
    g.add_color_stop_rgba(1, 0, 0, 0, 0)
    cx.set_source(g); cx.arc(0, 0, w, 0, 2*math.pi); cx.fill(); cx.restore()

# ---------- SEAMLESS LIMB (2-pass, no joint cut line) ----------
def limb(cx, x0, y0, x1, y1, wid, col):
    # pass 1: outer silhouette stroke only
    cx.set_line_cap(cairo.LINE_CAP_ROUND)
    cx.set_source_rgb(*C["ink"]); cx.set_line_width(wid + 6)
    cx.move_to(x0, y0); cx.line_to(x1, y1); cx.stroke()
    # pass 2: fill, no stroke across joint
    cx.set_source_rgb(*col); cx.set_line_width(wid)
    cx.move_to(x0, y0); cx.line_to(x1, y1); cx.stroke()
    # overlapping joint cap, stroke=None (hides seam)
    cx.arc(x1, y1, wid*0.5, 0, 2*math.pi); cx.fill()

def head(cx, cx0, cy0, r, skin, hair=True, glasses=False, bindi=False):
    cx.set_source_rgb(*C["ink"]); cx.arc(cx0, cy0, r+3, 0, 2*math.pi); cx.fill()
    cx.set_source_rgb(*skin); cx.arc(cx0, cy0, r, 0, 2*math.pi); cx.fill()
    if hair:
        cx.set_source_rgb(*C["hair"])
        cx.arc(cx0, cy0, r, math.pi*1.05, math.pi*1.95); cx.fill()
    # eyes
    cx.set_source_rgb(*C["ink"])
    cx.arc(cx0 - r*0.35, cy0 - r*0.05, r*0.09, 0, 2*math.pi); cx.fill()
    cx.arc(cx0 + r*0.35, cy0 - r*0.05, r*0.09, 0, 2*math.pi); cx.fill()
    if glasses:
        cx.set_source_rgb(*C["glass"]); cx.set_line_width(3)
        cx.arc(cx0 - r*0.35, cy0 - r*0.05, r*0.22, 0, 2*math.pi); cx.stroke()
        cx.arc(cx0 + r*0.35, cy0 - r*0.05, r*0.22, 0, 2*math.pi); cx.stroke()
        cx.move_to(cx0 - r*0.13, cy0-0.05*r); cx.line_to(cx0 + r*0.13, cy0-0.05*r); cx.stroke()
    if bindi:
        cx.set_source_rgb(*C["bindi"]); cx.arc(cx0, cy0 - r*0.5, r*0.08, 0, 2*math.pi); cx.fill()

# ---------- SETS ----------
def set_night_courtyard(cx):
    vgrad(cx, 0, H*0.08, 0, H*0.72, C["wall_lit"], C["wall_fall"]); cx.rectangle(0,0,W,H*0.72); cx.fill()
    vgrad(cx, 0, H*0.72, 0, H, C["floor_near"], C["floor_far"]); cx.rectangle(0,H*0.72,W,H*0.28); cx.fill()
    cx.set_source_rgb(*C["ink"]); cx.rectangle(0,0,W,H*0.06); cx.fill()
    # arches
    for ax in (0.09, 0.20, 0.68):
        cx.set_source_rgba(0,0,0,0.5)
        cx.rectangle(W*ax-70, H*0.24, 140, H*0.44); cx.fill()
    # lanterns L/R (symmetrical - never move)
    for lx in (0.25, 0.78):
        g = cairo.RadialGradient(W*lx, H*0.26, 0, W*lx, H*0.26, 150)
        g.add_color_stop_rgba(0, *C["lantern"], 0.55)
        g.add_color_stop_rgba(1, *C["lantern"], 0)
        cx.set_source(g); cx.arc(W*lx, H*0.26, 150, 0, 2*math.pi); cx.fill()
        cx.set_source_rgb(*C["cloth"]); cx.arc(W*lx, H*0.26, 16, 0, 2*math.pi); cx.fill()
    # tulsi + diya
    cx.set_source_rgb(0.78,0.72,0.63); cx.rectangle(W*0.33,H*0.60,W*0.07,H*0.10); cx.fill()
    cx.set_source_rgb(*C["tulsi"]); cx.arc(W*0.365,H*0.58,26,0,2*math.pi); cx.fill()
    g = cairo.RadialGradient(W*0.37,H*0.61,0,W*0.37,H*0.61,60)
    g.add_color_stop_rgba(0,*C["diya"],0.8); g.add_color_stop_rgba(1,*C["diya"],0)
    cx.set_source(g); cx.arc(W*0.37,H*0.61,60,0,2*math.pi); cx.fill()
    # maroon cloth flag
    cx.set_source_rgba(*C["cloth"],0.9); cx.rectangle(W*0.50,H*0.10,W*0.12,H*0.22); cx.fill()

def nikhil_sweep(cx, t):
    # ground + framing: char ~60% frame height, centred
    bx, by = W*0.51, H*0.86
    floor_shadow(cx, bx, by+6, 150)
    sweep = math.sin(t * 2*math.pi / (1.2)) * math.radians(18)   # 1.2s cycle, +-18deg
    lean = math.radians(12)
    # legs (seamless)
    limb(cx, bx-28, by-260, bx-40, by, 34, C["nik_jeans"])
    limb(cx, bx+28, by-260, bx+44, by, 34, C["nik_jeans"])
    # torso
    cx.save(); cx.translate(bx, by-250); cx.rotate(lean*0.3)
    cx.set_source_rgb(*C["ink"]); cx.rectangle(-58,-150,116,156); cx.fill()
    cx.set_source_rgb(*C["nik_shirt"]); cx.rectangle(-54,-146,108,150); cx.fill()
    cx.set_source_rgb(*C["nik_stripe"]); cx.move_to(-54,-120); cx.line_to(54,-70); cx.line_to(54,-50); cx.line_to(-54,-100); cx.close_path(); cx.fill()
    cx.restore()
    # head
    head(cx, bx+10, by-430, 60, C["skin"])
    # broom gripped both hands, shaft 55deg + sweep
    ang = math.radians(55) + sweep
    hx, hy = bx+40, by-300
    ex = hx + math.cos(ang)*360; ey = hy + math.sin(ang)*360
    cx.set_source_rgb(*C["broom"]); cx.set_line_width(10)
    cx.move_to(hx, hy); cx.line_to(ex, ey); cx.stroke()
    cx.set_source_rgb(0.55,0.42,0.22)
    for i in range(9):
        off=(i-4)*7; cx.move_to(ex,ey); cx.line_to(ex+off, ey+54); cx.stroke()
    # both hands grip
    limb(cx, bx-20, by-430, hx, hy-30, 26, C["skin"])
    limb(cx, bx-50, by-360, hx-10, hy+20, 26, C["skin"])

def dust(cx, n, t):
    for i in range(n):
        x = (W*0.3 + (i*131 % int(W*0.4)) + t*6) % W
        y = H*0.72 + (i*53 % int(H*0.26)) - (t*6 % 40)
        a = 0.55 + 0.2*math.sin(t*3+i)
        cx.set_source_rgba(*C["dust"], a)
        cx.arc(x, y, 2 + (i%3), 0, 2*math.pi); cx.fill()

def dadi_warning(cx, t):
    # warm bg, blurred feel via soft blocks
    cx.set_source_rgb(*C["warm_bg"]); cx.rectangle(0,0,W,H); cx.fill()
    g = cairo.RadialGradient(W*0.62,H*0.4,0,W*0.62,H*0.4,500)
    g.add_color_stop_rgba(0,0.94,0.86,0.76,0.5); g.add_color_stop_rgba(1,0.94,0.86,0.76,0)
    cx.set_source(g); cx.rectangle(0,0,W,H); cx.fill()
    bx, by = W*0.48, H*1.05
    # saree torso (close-up, chest-up)
    cx.set_source_rgb(*C["ink"]); cx.rectangle(bx-230,by-360,460,400); cx.fill()
    cx.set_source_rgb(*C["saree"]); cx.rectangle(bx-224,by-354,448,400); cx.fill()
    cx.set_source_rgb(*C["saree_bd"]); cx.rectangle(bx-224,by-354,24,400); cx.fill()
    # head
    head(cx, bx, by-470, 150, C["skin"], hair=True, glasses=True, bindi=True)
    # raised hand: point (index straight, others curled) - the FIX
    bob = math.sin(t*2*math.pi/2.0)*8
    px, py = bx+250, by-430+bob
    limb(cx, bx+150, by-330, px, py+70, 40, C["skin"])  # forearm
    cx.set_source_rgb(*C["skin"]); cx.arc(px, py+40, 42, 0, 2*math.pi); cx.fill()  # palm
    cx.set_source_rgb(*C["ink"]); cx.set_line_width(34); cx.set_line_cap(cairo.LINE_CAP_ROUND)
    cx.move_to(px, py+40); cx.line_to(px, py-70); cx.stroke()      # index up (ink base)
    cx.set_source_rgb(*C["skin"]); cx.set_line_width(26)
    cx.move_to(px, py+40); cx.line_to(px, py-66); cx.stroke()      # index fill
    cx.set_source_rgb(*C["skin_sh"]); cx.arc(px-20, py+50, 14,0,2*math.pi); cx.fill()  # curled knuckles hint

def kamla_silhouette(cx, t):
    cx.set_source_rgb(*C["night_amb"]); cx.rectangle(0,0,W,H); cx.fill()
    # moon beam from left window
    g = cairo.LinearGradient(0,0,W*0.5,H)
    g.add_color_stop_rgba(0,*C["moon"],0.5); g.add_color_stop_rgba(1,*C["moon"],0)
    cx.set_source(g); cx.rectangle(0,0,W*0.5,H); cx.fill()
    bx, by = W*0.42, H*0.9
    floor_shadow(cx, bx, by, 170, op=0.5)
    # bent-over silhouette (pure black, rim lit)
    sweep = math.sin(t*2*math.pi/1.4)*math.radians(14)
    cx.set_source_rgb(0.02,0.02,0.03)
    cx.save(); cx.translate(bx,by); cx.rotate(math.radians(22))
    cx.rectangle(-70,-330,140,330); cx.fill()          # torso bent
    cx.arc(0,-330,70,0,2*math.pi); cx.fill()            # head
    cx.restore()
    # long hair hanging
    cx.set_source_rgb(0.01,0.01,0.02)
    for i in range(10):
        cx.move_to(bx-40+i*9, by-360); cx.line_to(bx-60+i*9, by-180); cx.set_line_width(6); cx.stroke()
    # rim light left edge
    cx.set_source_rgba(*C["moon"],0.8); cx.set_line_width(3)
    cx.move_to(bx-70,by-40); cx.line_to(bx-110,by-320); cx.stroke()
    # broom
    ang = math.radians(70)+sweep
    cx.set_source_rgb(0.03,0.03,0.04); cx.set_line_width(9)
    cx.move_to(bx+30,by-120); cx.line_to(bx+30+math.cos(ang)*300, by-120+math.sin(ang)*300); cx.stroke()

# ---------- RENDER LOOP ----------
def render():
    if os.path.exists(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)
    for f in range(NFR):
        s, cx = surf()
        cx.set_source_rgb(0,0,0); cx.paint()
        tg = f / FPS
        if f < 120:                         # SHOT 1
            local = f/30.0
            z = 1.00 + 0.035*ease_out(min(f/120,1))     # push-in
            cx.save(); cx.translate(W/2,H/2); cx.scale(z,z); cx.translate(-W/2,-H/2)
            set_night_courtyard(cx); nikhil_sweep(cx, local); dust(cx, 14, local*6)
            cx.restore()
        elif f < 210:                       # SHOT 2
            dadi_warning(cx, (f-120)/30.0)
        else:                               # SHOT 3
            kamla_silhouette(cx, (f-210)/30.0)
        vignette(cx, 0.62)
        grain(cx, 0.03, 4)
        # dip-to-black: last 12 frames
        if f >= NFR-12:
            a = (f-(NFR-12))/12
            cx.set_source_rgba(0,0,0,a); cx.paint()
        # shot-2 dip-in first 8 frames
        if 120 <= f < 128:
            a = 1-((f-120)/8); cx.set_source_rgba(0,0,0,a); cx.paint()
        s.write_to_png(f"{OUT}/f{f:04d}.png")
        if f % 30 == 0: print(f"frame {f}/{NFR}")
    print("frames done")

def compile_mp4():
    cmd = ["ffmpeg","-y","-framerate",str(FPS),"-i",f"{OUT}/f%04d.png",
           "-c:v","libx264","-pix_fmt","yuv420p","-crf","18","growkaz_demo.mp4"]
    if shutil.which("ffmpeg"):
        subprocess.run(cmd, check=True); print("DONE -> growkaz_demo.mp4")
    else:
        print("ffmpeg not found. Run manually:\n  " + " ".join(cmd))

if __name__ == "__main__":
    render(); compile_mp4()
