# Renderiza as artes estáticas do Light Windows (mesma cena do papel de parede animado)
import math, random, numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
FONT = '/mnt/user-data/outputs/lw_anim/BricolageGrotesque.ttf'
AMBAR = (255, 184, 76); TXT = (242, 243, 247); LEMA = (255, 194, 122)

def fonte(px, peso):
    f = ImageFont.truetype(FONT, px)
    f.set_variation_by_axes([max(12, min(96, px)), peso, 100])
    return f

def cena(L, A, t=12.0, seed=7):
    y = np.linspace(0, 1, A)[:, None]
    base = np.array([16, 22, 42]) * (1 - y[..., None]) + np.array([7, 10, 20]) * y[..., None]
    img = np.broadcast_to(base, (A, L, 3)).astype(np.float64).copy()
    X, Y = np.meshgrid(np.arange(L), np.arange(A))
    d = np.hypot(X - L * .5, Y - A * .5); r0, r1 = A * .2, math.hypot(L, A) * .62
    v = np.clip((d - r0) / (r1 - r0), 0, 1)[..., None] * .55
    img *= (1 - v)
    sx, sy = L * .8, -A * .16
    ds = np.hypot(X - sx, Y - sy) / (A * .95)
    stops = [(0, (255, 206, 130, .62)), (.22, (255, 160, 60, .34)), (.55, (255, 120, 50, .10)), (1, (255, 120, 50, 0))]
    halo = np.zeros((A, L, 3))
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        m = (ds >= a) & (ds < b); k = ((ds - a) / (b - a))[m][:, None]
        c0 = np.array(ca[:3]) * ca[3]; c1 = np.array(cb[:3]) * cb[3]
        halo[m] = c0 * (1 - k) + c1 * k
    img += halo
    ang = np.arctan2(Y - sy, X - sx); dist = np.hypot(X - sx, Y - sy); alc = math.hypot(L, A) * 1.05
    rot = t * .012
    for i in range(22):
        a = i / 22 * 2 * math.pi + rot
        forca = .035 + .025 * math.sin(t * .5 + i * 1.7)
        dif = np.abs((ang - a + math.pi) % (2 * math.pi) - math.pi)
        m = (dif < .035) & (dist < alc)
        img[m] += np.array([255, 196, 120]) * (forca * (1 - dist[m] / alc))[:, None]
    out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8))
    rnd = random.Random(seed); dr = ImageDraw.Draw(out, 'RGBA')
    for _ in range(int(L * A / 26000)):
        x, yy, rr = rnd.random() * L, rnd.random() * A, rnd.random() * 1.6 + .4
        b = .25 + .35 * rnd.random(); q = rnd.random() < .55
        col = (255, 190, 110, int(255 * b)) if q else (210, 220, 255, int(255 * b * .7))
        dr.ellipse([x - rr, yy - rr, x + rr, yy + rr], fill=col)
    return out

def janela(tam, fundo_quadros=(255, 255, 255, 36), aceso=AMBAR, brilho=True):
    """Logo: grade 2x2 com o quadrado de baixo à direita aceso."""
    S = tam * 4; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    g = S * .08; q = (S - g) / 2; rad = q * .22
    for (cx, cy) in [(0, 0), (1, 0), (0, 1), (1, 1)]:
        x0, y0 = cx * (q + g), cy * (q + g)
        d.rounded_rectangle([x0, y0, x0 + q, y0 + q], rad, fill=aceso + (255,) if (cx, cy) == (1, 1) else fundo_quadros)
    im = im.resize((tam, tam), Image.LANCZOS)
    if brilho:
        glow = Image.new('RGBA', (tam * 2, tam * 2), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
        c = tam * .5 + tam * .5; gd.ellipse([tam * .55, tam * .55, tam * 1.45, tam * 1.45], fill=(255, 170, 50, 120))
        glow = glow.filter(ImageFilter.GaussianBlur(tam * .18))
        base = Image.new('RGBA', (tam * 2, tam * 2), (0, 0, 0, 0)); base.alpha_composite(glow); base.alpha_composite(im, (tam // 2, tam // 2))
        return base, tam // 2
    return im, 0

def marca(dr_img, x, y, alt, cor_txt=TXT, quadros=(255, 255, 255, 36), lema=None, brilho=True):
    """Logo + 'Light Windows' com base em (x,y) = canto sup. esquerdo do logo; alt = altura do logo."""
    lg, off = janela(alt, quadros, brilho=brilho)
    dr_img.alpha_composite(lg, (int(x - off), int(y - off)))
    d = ImageDraw.Draw(dr_img)
    fb, fl = fonte(int(alt * 1.05), 800), fonte(int(alt * 1.05), 300)
    tx = x + alt * 1.32; ty = y + alt * .5
    d.text((tx, ty), 'Light', font=fb, fill=cor_txt, anchor='lm')
    w = d.textlength('Light ', font=fb)
    d.text((tx + w, ty), 'Windows', font=fl, fill=cor_txt, anchor='lm')
    if lema:
        d.text((tx, y + alt * 1.25), lema, font=fonte(int(alt * .36), 300), fill=LEMA, anchor='lm')
    return tx + w + d.textlength('Windows', font=fl)
