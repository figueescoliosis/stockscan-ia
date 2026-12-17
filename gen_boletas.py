"""Genera boletas FICTICIAS (imagen + verdad de referencia en JSON) para pruebas y evaluación."""
import json
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

PROVEEDORES = ["DISTRIBUIDORA CENTRAL", "COMERCIAL ABC SPA", "MAYORISTA DEL SUR", "ALMACENES BIOBIO", "FRUTAS Y ABARROTES LOS ANGELES"]
PRODUCTOS = [("Arroz 1 kg", 1200), ("Aceite 1 L", 1800), ("Azucar 1 kg", 1100), ("Fideos 400 g", 750), ("Harina 1 kg", 990),
             ("Leche 1 L", 1050), ("Cafe 170 g", 3990), ("Te 100 bolsas", 2490), ("Sal 1 kg", 450), ("Atun lata", 1690),
             ("Porotos 1 kg", 2290), ("Lentejas 1 kg", 2190), ("Galletas 120 g", 690), ("Jugo polvo", 250), ("Detergente 3 kg", 6990)]
FONT = "C:/Windows/Fonts/consola.ttf"


def peso(n):
    return "$" + f"{n:,}".replace(",", ".")


def boleta(seed, out_dir):
    rnd = random.Random(seed)
    prov = rnd.choice(PROVEEDORES)
    numero = f"{rnd.randint(1000, 99999):08d}"
    fecha = f"{rnd.randint(1, 28):02d}/{rnd.randint(10, 12):02d}/2026"
    items = [{"producto": p, "cantidad": rnd.randint(1, 24), "precio": precio}
             for p, precio in rnd.sample(PRODUCTOS, rnd.randint(2, 5))]
    total = sum(i["cantidad"] * i["precio"] for i in items)

    f, fb = ImageFont.truetype(FONT, 22), ImageFont.truetype(FONT, 28)
    lines = [(prov, fb), (f"RUT: 76.{rnd.randint(100,999)}.{rnd.randint(100,999)}-{rnd.randint(0,9)}", f), ("Los Angeles, Chile", f),
             ("-" * 40, f), ("BOLETA ELECTRONICA", fb), (f"N° {numero}", f), (f"Fecha: {fecha}", f), ("-" * 40, f),
             (f"{'DESCRIPCION':<18}{'CANT':>5}{'P.UNIT':>9}", f)]
    lines += [(f"{i['producto']:<18}{i['cantidad']:>5}{peso(i['precio']):>9}", f) for i in items]
    lines += [("-" * 40, f), (f"{'TOTAL':<23}{peso(total):>9}", fb), ("-" * 40, f), ("Documento ficticio - fines academicos", f)]

    img = Image.new("RGB", (560, 70 + 38 * len(lines)), (250, 249, 244))
    d = ImageDraw.Draw(img)
    for n, (t, font) in enumerate(lines):
        w = d.textlength(t, font=font)
        x = (560 - w) / 2 if n < 8 or t.startswith("Documento") else 30
        d.text((x, 35 + 38 * n), t, fill=(30, 30, 30), font=font)
    # ruido leve: rotación y desenfoque, como una foto real
    img = img.rotate(rnd.uniform(-2, 2), expand=True, fillcolor=(210, 210, 205)).filter(ImageFilter.GaussianBlur(rnd.uniform(0, 0.8)))
    name = f"boleta_{seed:02d}"
    img.save(out_dir / f"{name}.png")
    truth = {"proveedor": prov, "numero": numero, "fecha": fecha, "items": items}
    (out_dir / f"{name}.json").write_text(json.dumps(truth, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    out = Path(__file__).parent / "datos_prueba"
    out.mkdir(exist_ok=True)
    for s in range(1, int(sys.argv[1] if len(sys.argv) > 1 else 20) + 1):
        boleta(s, out)
    print("Boletas generadas en", out)
