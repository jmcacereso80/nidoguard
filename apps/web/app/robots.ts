import type { MetadataRoute } from "next";
import { headers } from "next/headers";

// En holaporfa.app se permite indexar la pagina de inicio; la app (app.holaporfa.app) no se indexa.
export default async function robots(): Promise<MetadataRoute.Robots> {
  const h = await headers();
  const host = (h.get("x-forwarded-host") ?? h.get("host") ?? "").split(":")[0].toLowerCase();
  if ((host === "holaporfa.app" || host === "www.holaporfa.app")) return { rules: { userAgent: "*", allow: "/" }, sitemap: "https://holaporfa.app/sitemap.xml" };
  return { rules: { userAgent: "*", disallow: "/" } };
}
