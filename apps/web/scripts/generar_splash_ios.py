"""Genera las imagenes de arranque de iPhone (public/splash/*.png): mismo diseno que SplashArranque.tsx.
Uso: python3 apps/web/scripts/generar_splash_ios.py   (requiere playwright con chromium)
Si cambias el logotipo o los colores, vuelve a correrlo y actualiza lib/splashIos.ts si cambian las medidas."""
import io, pathlib, tempfile
from PIL import Image
from playwright.sync_api import sync_playwright

RAIZ = pathlib.Path(__file__).resolve().parent.parent
FUENTE = RAIZ / "node_modules/@fontsource-variable/manrope/files/manrope-latin-wght-normal.woff2"
SALIDA = RAIZ / "public/splash"
# (ancho css, alto css, factor de pixeles)
MEDIDAS = [(390, 844, 3), (393, 852, 3), (428, 926, 3), (430, 932, 3), (402, 874, 3), (440, 956, 3),
           (375, 812, 3), (414, 896, 2), (414, 896, 3), (375, 667, 2)]
BARRA = 50  # alto aprox. de la barra de estado: en la app el contenido se centra debajo de ella

HTML = """<!doctype html><meta charset=utf-8><style>
@font-face{font-family:M;src:url('file://%s');font-weight:200 800}
html,body{margin:0;height:100%%}
body{box-sizing:border-box;padding-top:%dpx;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;
 background:linear-gradient(165deg,#2F6285 0%%,#183B56 52%%,#0D2438 100%%);color:#F6F2EC;font-family:M,system-ui,sans-serif}
p{margin:0}
</style>
<svg width="86.4" height="96" viewBox="0 0 100 112">
<path d="M50 7 88 29v33c0 20-18 35-38 43C30 97 12 82 12 62V29z" fill="none" stroke="#F6F2EC" stroke-width="11" stroke-linejoin="round"/>
<circle cx="50" cy="39" r="11" fill="#D39A63"/>
<path d="M28 57q22 21 44 0" fill="none" stroke="#9CBBD3" stroke-width="9" stroke-linecap="round"/>
<path d="M27 71q22 13 44 0-9 22-22 22T27 71z" fill="#D39A63"/></svg>
<p style="font-size:30px;font-weight:800;letter-spacing:-0.6px">NidoGuard</p>
<p style="font-size:14px;font-weight:600;color:#9CBBD3">Mejor vida. Más valor.</p>"""

SALIDA.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as p:
    pagina = pathlib.Path(tmp) / "s.html"
    pagina.write_text(HTML % (FUENTE, BARRA))
    b = p.chromium.launch()
    for w, h, d in MEDIDAS:
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=d)
        pg.goto(f"file://{pagina}"); pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(150)
        destino = SALIDA / f"inicio-{w * d}x{h * d}.png"
        crudo = pg.screenshot(); pg.close()
        # iOS pide PNG; el degradado en color real pesa ~1.7 MB, en paleta de 256 colores con difuminado ~150 KB y sin bandas visibles.
        Image.open(io.BytesIO(crudo)).convert("RGB").quantize(colors=256, dither=Image.Dither.FLOYDSTEINBERG).save(destino, optimize=True)
        print(destino.name, destino.stat().st_size // 1024, "KB")
    b.close()
