import type { MetadataRoute } from "next";
import { headers } from "next/headers";

// En nidoguard.com se permite indexar la pagina de inicio; la app (app.nidoguard.com) no se indexa.
export default async function robots(): Promise<MetadataRoute.Robots> {
  const h = await headers();
  const host = (h.get("x-forwarded-host") ?? h.get("host") ?? "").split(":")[0].toLowerCase();
  if (host === "nidoguard.com") return { rules: { userAgent: "*", allow: "/" }, sitemap: "https://nidoguard.com/sitemap.xml" };
  return { rules: { userAgent: "*", disallow: "/" } };
}
