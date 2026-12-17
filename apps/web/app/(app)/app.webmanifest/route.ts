// Manifiesto de la PWA como ruta normal (no como app/manifest.ts): Next enlaza ese archivo en TODAS las paginas,
// y la pagina de inicio publica (holaporfa.app) no debe ofrecer instalar la app. El enlace lo pone app/(app)/layout.tsx.
const manifest = {
  id: "/inicio", name: "Porfa", short_name: "Porfa", description: "Tú dile a Porfa.",
  lang: "es-MX", start_url: "/inicio", scope: "/", display: "standalone", orientation: "portrait",
  background_color: "#2B4BF2", theme_color: "#2B4BF2",
  icons: [
    { src: "/icons/icon-192.png?v=2", sizes: "192x192", type: "image/png", purpose: "any" },
    { src: "/icons/icon-512.png?v=2", sizes: "512x512", type: "image/png", purpose: "any" },
    { src: "/icons/maskable-512.png?v=2", sizes: "512x512", type: "image/png", purpose: "maskable" },
  ],
};

export function GET() {
  return new Response(JSON.stringify(manifest), { headers: { "content-type": "application/manifest+json", "cache-control": "no-cache" } });
}
