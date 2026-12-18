import { execSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import type { NextConfig } from "next";

// Lee el .env de la raiz del repo (el mismo que usa la API). Lo leemos a mano:
// loadEnvConfig de Next omite el archivo cuando el proceso padre ya cargo su propio entorno.
// Nunca imprime valores.
function loadRootEnv() {
  const file = path.resolve(__dirname, "../..", ".env");
  if (!fs.existsSync(file)) return;
  for (const raw of fs.readFileSync(file, "utf8").split("\n")) {
    const line = raw.trim();
    if (!line || line.startsWith("#")) continue;
    const eq = line.indexOf("=");
    if (eq < 0) continue;
    const key = line.slice(0, eq).trim();
    const value = line.slice(eq + 1).trim().replace(/^['"]|['"]$/g, "");
    if (process.env[key] === undefined) process.env[key] = value;
  }
}
loadRootEnv();

// En el .env la clave publicable se llama CLERK_API_KEY. Clerk la busca como
// NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY tanto en servidor como en cliente.
process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY ??= process.env.CLERK_API_KEY ?? "";

// Version visible en pantalla: el commit con el que se arranco la web (git rev-parse).
let appVersion = process.env.GIT_SHA?.slice(0, 7) || "sin git";  // en produccion llega como GIT_SHA (la imagen no lleva .git)
try {
  if (process.env.GIT_SHA) throw new Error("usar GIT_SHA");
  appVersion = execSync("git rev-parse --short HEAD", { cwd: path.resolve(__dirname, "../..") }).toString().trim();
} catch {}

// En desarrollo todo entra por un solo host (dev.holaporfa.app, por el tunel de Cloudflare).
// La web reenvia /api/* a la API local, asi el celular no necesita un segundo dominio ni CORS.
const API_INTERNAL_URL = process.env.API_INTERNAL_URL ?? "http://127.0.0.1:8000";

const config: NextConfig = {
  transpilePackages: ["@nidoguard/design-tokens"],
  allowedDevOrigins: ["dev.holaporfa.app"],
  env: {
    NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY: process.env.NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY,
    NEXT_PUBLIC_APP_VERSION: process.env.GIT_SHA ? appVersion : `dev ${appVersion}`,
    APP_VERSION: process.env.GIT_SHA ? appVersion : `dev ${appVersion}`,  // la ruta /version la devuelve para detectar versiones nuevas
  },
  async rewrites() {
    return [
      { source: "/api/:path*", destination: `${API_INTERNAL_URL}/:path*` },
      { source: "/manifest.webmanifest", destination: "/app.webmanifest" },  // direccion anterior del manifiesto, por las apps ya instaladas
    ];
  },
  // Pantallas viejas de equipos de casa: ya no existen en Porfa
  async redirects() {
    return ["/equipos", "/equipos/:path*", "/cuidado", "/por-confirmar", "/escanear", "/alta/:path*", "/k/:path*", "/t/:path*", "/servicios", "/servicios/nuevo", "/hogar/tecnicos"].map((source) => ({ source, destination: "/inicio", permanent: false }));
  },
  async headers() {
    // El service worker nunca se guarda en cache: asi el telefono detecta una version nueva en cuanto entra.
    return [
      { source: "/sw.js", headers: [{ key: "Cache-Control", value: "no-cache, no-store, must-revalidate" }] },
      // Las páginas siempre se revisan contra el servidor, así al abrir la app se carga la versión más reciente (los archivos con hash sí se guardan).
      { source: "/((?!_next/static|_next/image|icons|fonts|marca|splash|notificaciones).*)", headers: [{ key: "Cache-Control", value: "no-cache, must-revalidate" }] },
    ];
  },
};
export default config;
