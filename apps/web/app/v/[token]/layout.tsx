import type { Metadata } from "next";

// Pagina para el tecnico: que no la indexen ni la vista previa muestre datos.
export const metadata: Metadata = { title: "Visita con NidoGuard", description: "Visita a domicilio", robots: { index: false, follow: false } };

export default function Layout({ children }: { children: React.ReactNode }) {
  return children;
}
