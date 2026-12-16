import type { MetadataRoute } from "next";

export default function sitemap(): MetadataRoute.Sitemap {
  return [
    { url: "https://holaporfa.app/", changeFrequency: "monthly", priority: 1 },
    { url: "https://holaporfa.app/privacidad", changeFrequency: "yearly", priority: 0.2 },
    { url: "https://holaporfa.app/terminos", changeFrequency: "yearly", priority: 0.2 },
  ];
}
