import type { MetadataRoute } from "next";
export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/inicio", name: "NidoGuard", short_name: "NidoGuard", description: "Mejor vida. Más valor.",
    lang: "es-MX", start_url: "/inicio", scope: "/", display: "standalone", orientation: "portrait",
    background_color: "#f6f2ec", theme_color: "#183b56",
    icons: [
      { src: "/icons/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
      { src: "/icons/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
      { src: "/icons/maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
    ],
  };
}
