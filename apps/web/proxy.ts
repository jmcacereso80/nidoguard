import { clerkMiddleware } from "@clerk/nextjs/server";
import { NextResponse, type NextFetchEvent, type NextRequest } from "next/server";

// Dominios publicos: holaporfa.app y www.holaporfa.app muestran la pagina de inicio (sin Clerk).
// Estructura acordada: holaporfa.app / www = inicio, app.holaporfa.app = app, api.holaporfa.app = API (app. y api. pasan a esos nombres cuando Juan cambie Cloudflare y Clerk).
// nidoguard.com (dominio anterior) manda a holaporfa.app. Todo lo demas (app.nidoguard.com, localhost, dev.nidoguard.com) sigue siendo la app.
// La app sigue en app.nidoguard.com mientras no se cambie el dominio de Clerk (decision de Juan, pendiente).
const SITIO = "holaporfa.app";
const SITIO_ANTERIOR = "nidoguard.com";
const APP = "https://app.nidoguard.com";
const clerk = clerkMiddleware();

function hostDe(req: NextRequest) {
  return (req.headers.get("x-forwarded-host") ?? req.headers.get("host") ?? "").split(",")[0].split(":")[0].trim().toLowerCase();
}

export default function proxy(req: NextRequest, ev: NextFetchEvent) {
  const host = hostDe(req);
  const { pathname, search } = req.nextUrl;
  if (host === `www.${SITIO_ANTERIOR}`) return NextResponse.redirect(`https://${SITIO}${pathname}${search}`, 301);
  if (host === SITIO_ANTERIOR) {
    if (["/", "/privacidad", "/terminos"].includes(pathname)) return NextResponse.redirect(`https://${SITIO}${pathname}${search}`, 302);
    if (["/robots.txt", "/sitemap.xml"].includes(pathname)) return NextResponse.next();
    return NextResponse.redirect(`${APP}${pathname}${search}`, 302);
  }
  if (host === SITIO || host === `www.${SITIO}`) {  // holaporfa.app y www.holaporfa.app muestran la misma pagina de inicio
    if (pathname === "/") return NextResponse.rewrite(new URL("/landing", req.url));
    if (["/privacidad", "/terminos", "/robots.txt", "/sitemap.xml"].includes(pathname)) return NextResponse.next();
    return NextResponse.redirect(`${APP}${pathname}${search}`, 302); // cualquier otra ruta es de la app
  }
  return clerk(req, ev);
}

export const config = { matcher: ["/((?!_next|.*\\..*).*)", "/(api|trpc)(.*)", "/(robots.txt|sitemap.xml)"] };
