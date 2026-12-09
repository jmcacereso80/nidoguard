import type { Metadata, Viewport } from "next";
import "./globals.css";
import { GoogleTag } from "@/components/GoogleTag";

// Layout raiz: solo lo comun a la app y a la pagina de inicio publica (nidoguard.com).
// Clerk, TanStack Query y el manifiesto de la PWA viven en app/(app)/layout.tsx.
export const metadata: Metadata = {
  title: "NidoGuard",
  description: "Mejor vida. Más valor.",
  icons: { icon: [{ url: "/icons/favicon-32.png?v=2", sizes: "32x32", type: "image/png" }, { url: "/icons/icon-192.png?v=2", sizes: "192x192", type: "image/png" }], apple: "/icons/apple-touch-icon.png?v=2" },
};
export const viewport: Viewport = { themeColor: "#183b56", width: "device-width", initialScale: 1 };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    // suppressHydrationWarning: extensiones del navegador (p. ej. Chrome) agregan atributos a <html> antes de hidratar.
    <html lang="es-MX" suppressHydrationWarning>
      <body>
        <GoogleTag />
        {children}
      </body>
    </html>
  );
}
