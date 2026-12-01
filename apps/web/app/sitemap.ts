import type { MetadataRoute } from "next";

export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: "https://nidoguard.com/", changeFrequency: "monthly", priority: 1 },
    { url: "https://nidoguard.com/privacidad", changeFrequency: "yearly", priority: 0.2 },
    { url: "https://nidoguard.com/terminos", changeFrequency: "yearly", priority: 0.2 },
  ];
}
