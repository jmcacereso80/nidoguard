/** Isotipo oficial: escudo marino, circulo cobre, curva azul, curva cobre. Pendiente: SVG vectorial entregado por diseno.
 *  `tone="dark"` es la version para fondos azul oscuro: el escudo pasa a marfil y los acentos se aclaran un poco. */
export function Logo({ size = 30, tone = "light" }: { size?: number; tone?: "light" | "dark" }) {
  const c = tone === "dark"
    ? { escudo: "#F6F2EC", punto: "#D39A63", curva: "#9CBBD3", base: "#D39A63" }
    : { escudo: "#183B56", punto: "#C18B58", curva: "#7399B5", base: "#C18B58" };
  return (
    <svg width={size * 0.9} height={size} viewBox="0 0 100 112" role="img" aria-label="NidoGuard" style={{ flex: "none", display: "block" }}>
      <path d="M50 7 88 29v33c0 20-18 35-38 43C30 97 12 82 12 62V29z" fill="none" stroke={c.escudo} strokeWidth="11" strokeLinejoin="round" />
      <circle cx="50" cy="39" r="11" fill={c.punto} />
      <path d="M28 57q22 21 44 0" fill="none" stroke={c.curva} strokeWidth="9" strokeLinecap="round" />
      <path d="M27 71q22 13 44 0-9 22-22 22T27 71z" fill={c.base} />
    </svg>
  );
}
