import type { Metadata } from "next";
import { ClerkProvider } from "@clerk/nextjs";
import { esMX } from "@clerk/localizations";
import Providers from "./providers";
import { clerkAppearance } from "@/lib/clerkAppearance";
import { SplashArranque } from "@/components/SplashArranque";
import { imagenesDeArranque } from "@/lib/splashIos";

export const metadata: Metadata = {
  manifest: "/app.webmanifest",
  appleWebApp: { capable: true, title: "NidoGuard", statusBarStyle: "default", startupImage: imagenesDeArranque() },
  // Next solo emite "mobile-web-app-capable"; iOS necesita ademas esta para usar las imagenes de arranque.
  other: { "apple-mobile-web-app-capable": "yes" },
};

// La localización de Clerk trae una errata ("Inicar") y deja un texto en inglés; los corregimos aquí.
const textos = {
  ...esMX,
  formFieldInputPlaceholder__signUpPassword: "Crea una contraseña",
  signUp: { ...esMX.signUp, start: { ...esMX.signUp?.start, actionLink: "Iniciar sesión" } },
};

export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
    <link rel="preconnect" href="https://clerk.nidoguard.com" crossOrigin="" />
    <ClerkProvider localization={textos} appearance={clerkAppearance} signInUrl="/sign-in" signUpUrl="/sign-up"
      signInFallbackRedirectUrl="/inicio" signUpFallbackRedirectUrl="/inicio">
      <SplashArranque />
      <Providers>{children}</Providers>
    </ClerkProvider>
    </>
  );
}
