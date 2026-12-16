/** Tema plano de Porfa para los formularios de Clerk (crear cuenta, iniciar sesion y codigo por correo). */
const glass = {
  background: "#FFFFFF",
  border: "1px solid rgba(18,38,63,0.08)",
  boxShadow: "0 2px 10px rgba(18,38,63,0.06)",
};

const crema = "#FBFCFE";
const sinVidrio = { backdropFilter: "none", WebkitBackdropFilter: "none" };

export const clerkAppearance = {
  // Ventana "Cuenta" (Administrar cuenta): todo sobre fondo crema solido, sin vidrio.
  userProfile: {
    elements: {
      cardBox: { background: crema, borderRadius: "28px", border: "1px solid rgba(18,38,63,0.12)", boxShadow: "0 24px 60px rgba(18,38,63,0.35)", overflow: "hidden", ...sinVidrio },
      card: { background: crema, boxShadow: "none", border: "none", borderRadius: "0", padding: "0", ...sinVidrio },
      navbar: { background: crema, ...sinVidrio },
      navbarButton__apiKeys: { display: "none" }, // Porfa no usa claves de API de usuario
      navbarMobileMenuRow: { background: crema },
      navbarMobileMenuButton: { background: crema },
      scrollBox: { background: crema },
      pageScrollBox: { background: crema },
      page: { background: crema },
      profileSection: { background: "transparent" },
      footer: { background: crema, ...sinVidrio },
    },
  },
  layout: { logoPlacement: "none" as const, socialButtonsVariant: "blockButton" as const },
  variables: {
    colorPrimary: "#2B4BF2",
    colorText: "#12263F",
    colorTextSecondary: "#4A5B73",
    colorBackground: "#FBFCFE", // solido: con transparente, los menus y la ventana "Cuenta" se mezclaban con la pantalla de atras
    colorInputBackground: "rgba(255,255,255,0.7)",
    colorInputText: "#12263F",
    colorDanger: "#C4302B",
    colorSuccess: "#2B4BF2",
    fontFamily: "'Manrope', system-ui, sans-serif",
    fontWeight: { normal: 500, medium: 700, bold: 800 },
    borderRadius: "18px",
  },
  elements: {
    rootBox: { width: "100%" },
    cardBox: { width: "100%", boxShadow: "none", background: "transparent" },
    card: { ...glass, borderRadius: "30px", padding: "28px 22px" },
    headerTitle: { fontWeight: 800, fontSize: "26px", letterSpacing: "-0.5px" },
    headerSubtitle: { color: "#4A5B73" },
    formButtonPrimary: {
      minHeight: "54px", borderRadius: "999px", fontWeight: 800, fontSize: "16px", textTransform: "none" as const,
      background: "linear-gradient(150deg, rgba(201,220,255,0.92), rgba(18,38,63,0.97))",
      border: "1px solid rgba(255,255,255,0.35)",
      boxShadow: "0 12px 26px rgba(18,38,63,0.28), inset 0 1px 0 rgba(255,255,255,0.4)",
    },
    socialButtonsBlockButton: { minHeight: "52px", borderRadius: "999px", background: "rgba(255,255,255,0.7)", border: "1px solid rgba(255,255,255,0.85)", fontWeight: 700 },
    formFieldInput: { minHeight: "52px", borderRadius: "18px", border: "1px solid rgba(255,255,255,0.85)", boxShadow: "inset 0 1px 2px rgba(18,38,63,0.08)", fontWeight: 600 },
    formFieldLabel: { fontWeight: 700, color: "#12263F" },
    otpCodeFieldInput: { minHeight: "56px", borderRadius: "16px", border: "1px solid rgba(255,255,255,0.85)", fontWeight: 800, fontSize: "22px" },
    footerActionLink: { color: "#2B4BF2", fontWeight: 800 },
    formResendCodeLink: { color: "#2B4BF2", fontWeight: 800 },
    identityPreview: { borderRadius: "999px", background: "rgba(255,255,255,0.7)", border: "1px solid rgba(255,255,255,0.85)" },
    footer: { background: "transparent" },
    modalBackdrop: { background: "rgba(16,43,64,0.45)" },
    modalContent: { background: "transparent", ...sinVidrio },
    // Menu de la cuenta (el circulo de arriba): fondo solido para que no se transparente con la pantalla de atras.
    userButtonPopoverCard: {
      background: "#FBFCFE", backdropFilter: "none", WebkitBackdropFilter: "none", borderRadius: "26px",
      border: "1px solid rgba(18,38,63,0.12)", boxShadow: "0 18px 44px rgba(18,38,63,0.28)", overflow: "hidden",
    },
    userButtonPopoverMain: { background: "#FBFCFE" },
    userButtonPopoverActions: { background: "#FBFCFE" },
    userButtonPopoverActionButton: { minHeight: "52px", fontWeight: 700 },
    userButtonPopoverFooter: { background: "#FBFCFE", backdropFilter: "none", WebkitBackdropFilter: "none" },
  },
};
