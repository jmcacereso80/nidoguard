import type { Metadata } from "next";
import Link from "next/link";
import { Logo } from "@/components/Logo";

export const metadata: Metadata = { title: "Aviso de privacidad · NidoGuard", robots: { index: false } };

export default function Page() {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col px-5 pb-12 pt-10">
      <Link href="/" aria-label="NidoGuard, inicio"><Logo size={38} /></Link>
      <h1 className="mt-8 text-[30px] font-extrabold leading-[1.1] tracking-[-0.8px] text-ink">Aviso de privacidad</h1>
      <p className="mt-4 text-[16px] leading-relaxed text-muted">Estamos terminando la versión final de este documento. Mientras tanto, si tienes dudas sobre tus datos o tu cuenta, escríbenos a <a className="font-bold text-navy underline underline-offset-4" href="mailto:hola@nidoguard.com">hola@nidoguard.com</a>.</p>
      <h2 className="mt-8 text-[20px] font-extrabold tracking-tight text-ink">Medición de visitas</h2>
      <p className="mt-2 text-[15px] leading-relaxed text-muted">Usamos Google Tag Manager y Google Analytics para contar cuántas personas visitan NidoGuard y qué pantallas usan, y así mejorar la app. Para eso se usan cookies y se recopilan datos generales: páginas vistas, tipo de dispositivo y navegador, ciudad aproximada y cómo llegaste a nosotros. No usamos estas herramientas para medir las páginas de activación de kits, etiquetas o visitas, que llevan códigos privados, y no vendemos tus datos.</p>
      <p className="mt-3 text-[15px] leading-relaxed text-muted">Si prefieres no participar, puedes bloquear las cookies desde tu navegador o instalar el <a className="font-bold text-navy underline" href="https://tools.google.com/dlpage/gaoptout" target="_blank" rel="noopener noreferrer">complemento de Google para inhabilitar Analytics</a>.</p>
      <Link className="btn btn-ghost mt-8 w-full" href="/">Volver al inicio</Link>
    </main>
  );
}
