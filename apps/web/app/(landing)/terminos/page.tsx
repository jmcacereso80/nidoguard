import type { Metadata } from "next";
import Link from "next/link";
import { Logo } from "@/components/Logo";

export const metadata: Metadata = { title: "Términos y condiciones · NidoGuard", robots: { index: false } };

export default function Page() {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col px-5 pb-12 pt-10">
      <Link href="/" aria-label="NidoGuard, inicio"><Logo size={38} /></Link>
      <h1 className="mt-8 text-[30px] font-extrabold leading-[1.1] tracking-[-0.8px] text-ink">Términos y condiciones</h1>
      <p className="mt-4 text-[16px] leading-relaxed text-muted">Estamos terminando la versión final de este documento. Mientras tanto, si tienes dudas sobre tus datos o tu cuenta, escríbenos a <a className="font-bold text-navy underline underline-offset-4" href="mailto:hola@nidoguard.com">hola@nidoguard.com</a>.</p>
      <Link className="btn btn-ghost mt-8 w-full" href="/">Volver al inicio</Link>
    </main>
  );
}
