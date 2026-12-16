import type { Metadata } from "next";
import Landing from "@/components/landing/Landing";
import "./landing.css";

const titulo = "Porfa — Tú dile a Porfa";
const descripcion = "Porfa hace tus pendientes por WhatsApp y por teléfono: consigue técnicos, compara y agenda. Nada se paga sin tu OK.";

export const metadata: Metadata = {
  metadataBase: new URL("https://holaporfa.app"),
  title: titulo,
  description: descripcion,
  alternates: { canonical: "/" },
  openGraph: { title: titulo, description: descripcion, url: "https://holaporfa.app", siteName: "Porfa", locale: "es_MX", type: "website", images: [{ url: "/og.png", width: 1200, height: 630, alt: "Porfa. Tú dile a Porfa." }] },
  twitter: { card: "summary_large_image", title: titulo, description: descripcion, images: ["/og.png"] },
};

export default function Page() {
  return <Landing />;
}
