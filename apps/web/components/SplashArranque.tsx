import { Logo } from "./Logo";

/**
 * Pantalla de arranque: viene en el primer HTML (estilos en linea, sin esperar al CSS ni al JavaScript),
 * asi el telefono pinta azul con el logotipo desde el primer instante en lugar de blanco.
 * La quita <Arranque /> en cuanto hay algo real que mostrar.
 */
export function SplashArranque() {
  return (
    <>
      <div
        id="ng-splash"
        aria-hidden="true"
        style={{
          position: "fixed", inset: 0, zIndex: 9999, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 14,
          background: "linear-gradient(165deg,#2F6285 0%,#183B56 52%,#0D2438 100%)", color: "#F6F2EC", transition: "opacity .25s ease",
        }}
      >
        <Logo size={96} tone="dark" />
        <p style={{ margin: 0, fontSize: 30, fontWeight: 800, letterSpacing: "-0.6px" }}>NidoGuard</p>
        <p style={{ margin: 0, fontSize: 14, fontWeight: 600, color: "#9CBBD3" }}>Mejor vida. Más valor.</p>
      </div>
      <style id="ng-splash-fondo">{"html{background:#183B56}"}</style>
      <noscript><style>{"#ng-splash,#ng-splash-fondo{display:none!important}"}</style></noscript>
    </>
  );
}
