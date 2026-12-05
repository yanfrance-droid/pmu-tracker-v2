"""Met les captures de capture.py dans un cadre de téléphone (barre d'état, îlot, ombre) et compose la bannière du
README (docs/captures/banniere.png). Usage : python outils/captures_ecran/cadre.py brut docs/captures"""
import glob, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SRC, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)
VERT = (15, 61, 46)
F = "C:/Windows/Fonts/"
def font(nom, t):
    for n in (nom, "segoeuib.ttf", "arialbd.ttf"):
        try: return ImageFont.truetype(F + n, t)
        except OSError: pass
    return ImageFont.load_default()


def barre_etat(w, h, couleur):
    """Barre d'état type smartphone (heure, réseau, wi-fi, batterie) en blanc sur la couleur de l'en-tête."""
    im = Image.new("RGB", (w, h), couleur)
    d = ImageDraw.Draw(im)
    d.text((150, h // 2 + 6), "14:02", font=font("seguisb.ttf", 50), fill="white", anchor="mm")
    x = w - 300
    for i in range(4):                                     # réseau
        bh = 14 + i * 9
        d.rounded_rectangle((x + i * 17, h // 2 + 22 - bh, x + i * 17 + 11, h // 2 + 22), 3, fill="white")
    cx, cy = w - 190, h // 2 + 20                          # wi-fi
    for r in (36, 24, 12):
        d.pieslice((cx - r, cy - r, cx + r, cy + r), 225, 315, fill="white")
        if r > 12:
            d.pieslice((cx - r + 6, cy - r + 6, cx + r - 6, cy + r - 6), 225, 315, fill=couleur)
    bx, by = w - 140, h // 2 - 14                          # batterie
    d.rounded_rectangle((bx, by, bx + 70, by + 34), 9, outline="white", width=4)
    d.rounded_rectangle((bx + 7, by + 7, bx + 52, by + 27), 4, fill="white")
    d.rounded_rectangle((bx + 74, by + 11, bx + 79, by + 23), 2, fill="white")
    return im


def telephone(capture: Image.Image) -> Image.Image:
    w, h = capture.size                                    # 1170 x 2532
    sb = 150
    couleur = capture.getpixel((10, 10))[:3]
    ecran = Image.new("RGB", (w, h + sb))
    ecran.paste(barre_etat(w, sb, couleur), (0, 0))
    ecran.paste(capture.convert("RGB"), (0, sb))
    d = ImageDraw.Draw(ecran)
    d.rounded_rectangle((w // 2 - 190, 30, w // 2 + 190, 128), 49, fill="black")        # îlot de la caméra
    b, rayon = 44, 170
    W, H = w + 2 * b, h + sb + 2 * b
    marge = 120
    tel = Image.new("RGBA", (W + 2 * marge, H + 2 * marge), (0, 0, 0, 0))
    ombre = Image.new("L", tel.size, 0)
    ImageDraw.Draw(ombre).rounded_rectangle((marge + 10, marge + 40, marge + W - 10, marge + H + 20), rayon, fill=150)
    ombre = ombre.filter(ImageFilter.GaussianBlur(45))
    tel.paste(Image.new("RGBA", tel.size, (0, 0, 0, 255)), (0, 0), ombre)
    dt = ImageDraw.Draw(tel)
    for (y0, y1) in ((480, 620), (700, 900), (940, 1140)):                              # boutons
        dt.rounded_rectangle((marge - 9, marge + y0, marge + 6, marge + y1), 6, fill=(40, 40, 44))
    dt.rounded_rectangle((marge + W - 6, marge + 760, marge + W + 9, marge + 1080), 6, fill=(40, 40, 44))
    dt.rounded_rectangle((marge, marge, marge + W, marge + H), rayon, fill=(28, 28, 30))
    dt.rounded_rectangle((marge + 5, marge + 5, marge + W - 5, marge + H - 5), rayon - 5, outline=(70, 70, 76), width=3)
    masque = Image.new("L", ecran.size, 0)
    ImageDraw.Draw(masque).rounded_rectangle((0, 0, w, h + sb), rayon - b + 6, fill=255)
    tel.paste(ecran, (marge + b, marge + b), masque)
    return tel


def degrade(w, h, c1, c2):
    im = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(im)
    for y in range(h):
        t = y / (h - 1)
        d.line([(0, y), (w, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip(c1, c2)))
    return im


tels = {}
for f in sorted(glob.glob(os.path.join(SRC, "*.png"))):
    nom = os.path.splitext(os.path.basename(f))[0]
    t = telephone(Image.open(f))
    tels[nom] = t
    petit = t.resize((620, round(t.height * 620 / t.width)), Image.LANCZOS)
    petit.save(os.path.join(OUT, nom + ".png"), optimize=True)
    print(nom, petit.size)

# bannière : 3 téléphones sur fond vert, titre
BW, BH = 3200, 1700
fond = degrade(BW, BH, (11, 46, 35), (31, 122, 85)).convert("RGBA")
lignes = Image.new("RGBA", fond.size, (0, 0, 0, 0))
dl = ImageDraw.Draw(lignes)
for i in range(0, BW + BH, 180):                                                     # fines diagonales discrètes
    dl.line([(i, 0), (i - BH, BH)], fill=(255, 255, 255, 14), width=3)
halo = Image.new("RGBA", fond.size, (0, 0, 0, 0))
ImageDraw.Draw(halo).ellipse((1500, -300, 3300, 1500), fill=(120, 220, 170, 60))
fond.alpha_composite(halo.filter(ImageFilter.GaussianBlur(220)))
fond.alpha_composite(lignes)
d = ImageDraw.Draw(fond)
d.text((150, 470), "PMU Tracker", font=font("segoeuib.ttf", 170), fill="white", anchor="ls")
d.text((156, 600), "Le choix des chevaux, au pouce.", font=font("segoeui.ttf", 74), fill=(214, 236, 226), anchor="ls")
puces = ["Chances calculées, rôles et repères", "Sélections par pari, ticket au comptoir",
         "Bilan honnête face au favori", "Sauvegarde Nextcloud aux jours choisis"]
for k, p in enumerate(puces):
    y = 790 + k * 120
    d.ellipse((160, y - 22, 196, y + 14), fill=(242, 201, 76))
    d.text((230, y), p, font=font("segoeui.ttf", 56), fill="white", anchor="lm")
calque = Image.new("RGBA", fond.size, (0, 0, 0, 0))
places = [("02_course", 0.50, 1780, 230, -4), ("06_bilan", 0.50, 2720, 230, 4), ("03_chevaux", 0.56, 2250, 130, 0)]
for nom, ech, cx, y, angle in places:
    t = tels[nom]
    t = t.resize((round(t.width * ech), round(t.height * ech)), Image.LANCZOS).rotate(angle, resample=Image.BICUBIC, expand=True)
    calque.alpha_composite(t, (cx - t.width // 2, y))
fond.alpha_composite(calque)
fond = fond.convert("RGB").resize((1600, 850), Image.LANCZOS)
fond.save(os.path.join(OUT, "banniere.png"), optimize=True)
print("banniere", fond.size)
