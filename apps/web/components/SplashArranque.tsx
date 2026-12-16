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
          background: "#2B4BF2", color: "#FBFCFE", transition: "opacity .25s ease",
        }}
      >
        <Logo size={64} tone="dark" />
        <p style={{ margin: 0, fontSize: 14, fontWeight: 600, color: "#C9DCFF" }}>Tú dile a Porfa.</p>
      </div>
      <style id="ng-splash-fondo">{"html{background:#2B4BF2}"}</style>
      <noscript><style>{"#ng-splash,#ng-splash-fondo{display:none!important}"}</style></noscript>
    </>
  );
}
