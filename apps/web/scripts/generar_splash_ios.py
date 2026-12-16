"""Genera las imagenes de arranque de iPhone (public/splash/*.png): mismo diseno que SplashArranque.tsx.
Uso: python3 apps/web/scripts/generar_splash_ios.py   (requiere playwright con chromium)
Si cambias el logotipo o los colores, vuelve a correrlo y actualiza lib/splashIos.ts si cambian las medidas."""
import io, pathlib, tempfile
from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "public/fonts/Manrope.woff2"
LOGO = (RAIZ / "public/marca/porfa-logotipo-sobre-azul.svg").read_text()
SALIDA = RAIZ / "public/splash"
# (ancho css, alto css, factor de pixeles)
MEDIDAS = [(390, 844, 3), (393, 852, 3), (428, 926, 3), (430, 932, 3), (402, 874, 3), (440, 956, 3),
           (375, 812, 3), (414, 896, 2), (414, 896, 3), (375, 667, 2)]
BARRA = 50  # alto aprox. de la barra de estado: en la app el contenido se centra debajo de ella

HTML = """<!doctype html><meta charset=utf-8><style>
@font-face{font-family:M;src:url('file://%s');font-weight:200 800}
html,body{margin:0;height:100%%}
body{box-sizing:border-box;padding-top:%dpx;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;
 background:#2B4BF2;color:#F5F7FC;font-family:M,system-ui,sans-serif}
p{margin:0}
</style>
%s
<p style="font-size:14px;font-weight:600;color:#C9DCFF">Tú dile a Porfa.</p>"""

SALIDA.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    pagina = pathlib.Path(tmp) / "s.html"
    pagina.write_text(HTML % (FUENTE, BARRA, LOGO.replace('<svg ', '<svg width="220" ', 1)))
    b = p.chromium.launch()
    for w, h, d in MEDIDAS:
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=d)
        pg.goto(f"file://{pagina}"); pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(150)
        destino = SALIDA / f"inicio-{w * d}x{h * d}.png"
        crudo = pg.screenshot(); pg.close()
        # iOS pide PNG; paleta de 256 colores para que pesen poco.
        Image.open(io.BytesIO(crudo)).convert("RGB").quantize(colors=256, dither=Image.Dither.FLOYDSTEINBERG).save(destino, optimize=True)
        print(destino.name, destino.stat().st_size // 1024, "KB")
    b.close()
