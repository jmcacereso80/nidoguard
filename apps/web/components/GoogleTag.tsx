"use client";
import Script from "next/script";
import { usePathname } from "next/navigation";

// Google Tag Manager para medir visitantes. El ID es publico (va en el HTML de cualquier sitio).
const GTM_ID = process.env.NEXT_PUBLIC_GTM_ID ?? "GTM-KW6BPR6T";

// Rutas con codigos o tokens en la URL (activacion de kit, etiqueta, pase de visita): no se miden,
// para que un codigo secreto nunca llegue a Google en la direccion de la pagina.
const SIN_MEDIR = /^\/(k|t|v)(\/|$)/;

export function GoogleTag() {
  const ruta = usePathname() ?? "";
  if (process.env.NODE_ENV !== "production" || !GTM_ID || SIN_MEDIR.test(ruta)) return null;
  return (
    <Script id="gtm" strategy="afterInteractive">
      {`window.dataLayer=window.dataLayer||[];window.dataLayer.push({'gtm.start':new Date().getTime(),event:'gtm.js'});var f=document.getElementsByTagName('script')[0],j=document.createElement('script');j.async=true;j.src='https://www.googletagmanager.com/gtm.js?id=${GTM_ID}';f.parentNode.insertBefore(j,f);`}
    </Script>
  );
}
