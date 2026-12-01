import { clerkMiddleware } from "@clerk/nextjs/server";
import { NextResponse, type NextFetchEvent, type NextRequest } from "next/server";

// Dominios publicos: nidoguard.com muestra la pagina de inicio (sin Clerk); www redirige al dominio principal.
// Todo lo demas (app.nidoguard.com, localhost, dev.nidoguard.com) sigue siendo la app.
const SITIO = "nidoguard.com";
const APP = "https://app.nidoguard.com";
const clerk = clerkMiddleware();

function hostDe(req: NextRequest) {
  return (req.headers.get("x-forwarded-host") ?? req.headers.get("host") ?? "").split(",")[0].split(":")[0].trim().toLowerCase();
}

export default function proxy(req: NextRequest, ev: NextFetchEvent) {
  const host = hostDe(req);
  const { pathname, search } = req.nextUrl;
  if (host === `www.${SITIO}`) return NextResponse.redirect(`https://${SITIO}${pathname}${search}`, 301);
  if (host === SITIO) {
    if (pathname === "/") return NextResponse.rewrite(new URL("/landing", req.url));
    if (["/privacidad", "/terminos", "/robots.txt", "/sitemap.xml"].includes(pathname)) return NextResponse.next();
    return NextResponse.redirect(`${APP}${pathname}${search}`, 302); // cualquier otra ruta es de la app
  }
  return clerk(req, ev);
}

export const config = { matcher: ["/((?!_next|.*\\..*).*)", "/(api|trpc)(.*)", "/(robots.txt|sitemap.xml)"] };
