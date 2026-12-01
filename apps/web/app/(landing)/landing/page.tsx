import type { Metadata } from "next";
import Landing from "@/components/landing/Landing";
import "./landing.css";

const titulo = "NidoGuard — Cuida tus equipos y conserva su valor";
const descripcion = "Registra tus equipos con una foto, recibe avisos de mantenimiento y pide cotizaciones a técnicos verificados. Hasta 3 equipos gratis.";

export const metadata: Metadata = {
  metadataBase: new URL("https://nidoguard.com"),
  title: titulo,
  description: descripcion,
  alternates: { canonical: "/" },
  openGraph: { title: titulo, description: descripcion, url: "https://nidoguard.com", siteName: "NidoGuard", locale: "es_MX", type: "website", images: [{ url: "/og.png", width: 1200, height: 630, alt: "NidoGuard. Mejor vida. Más valor." }] },
  twitter: { card: "summary_large_image", title: titulo, description: descripcion, images: ["/og.png"] },
};

export default function Page() {
  return <Landing />;
}
