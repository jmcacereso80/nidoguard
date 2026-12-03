import type { Metadata } from "next";
import { ClerkProvider } from "@clerk/nextjs";
import { esMX } from "@clerk/localizations";
import Providers from "./providers";
import { clerkAppearance } from "@/lib/clerkAppearance";
import { SplashArranque } from "@/components/SplashArranque";

export const metadata: Metadata = {
  manifest: "/app.webmanifest",
  appleWebApp: { capable: true, title: "NidoGuard", statusBarStyle: "default" },
};

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <ClerkProvider localization={esMX} appearance={clerkAppearance}>
      <SplashArranque />
      <Providers>{children}</Providers>
    </ClerkProvider>
  );
}
