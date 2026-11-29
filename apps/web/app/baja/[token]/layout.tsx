import type { Metadata } from "next";

// Pagina de baja de correos: que no la indexen.
export const metadata: Metadata = { title: "Avisos por correo · NidoGuard", description: "Administra los avisos por correo", robots: { index: false, follow: false } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
