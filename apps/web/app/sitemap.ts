import type { MetadataRoute } from "next";
import { ARTICLES } from "@/lib/learn";
import { ROUTES, SITE_URL } from "@/lib/site";

export const dynamic = "force-static";

export default function sitemap(): MetadataRoute.Sitemap {
  const now = new Date();
  const paths = [...ROUTES, ...ARTICLES.map((a) => `learn/${a.slug}`)];
  return paths.map((p) => ({
    url: `${SITE_URL}/${p ? `${p}/` : ""}`,
    lastModified: now,
    changeFrequency: ["", "markets", "news", "crypto", "calendar"].includes(p) ? "hourly" : "weekly",
    priority: p === "" ? 1 : p.startsWith("legal") ? 0.3 : 0.7,
  }));
}
