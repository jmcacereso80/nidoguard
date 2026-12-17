import Link from "next/link";
import { Logo } from "@/components/Logo";

const puntos = [
  { t: "Pídelo en la app", d: "Dile qué necesitas, por texto o audio." },
  { t: "Porfa se encarga", d: "Le escribe por WhatsApp o le llama al lugar por ti." },
  { t: "Tú das el OK", d: "Te enseña la respuesta y queda agendado." },
];

export default function Bienvenida() {
  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-md flex-col px-4 pb-10 pt-14">
      <div className="flex flex-1 flex-col items-center justify-center text-center">
        <Logo size={56} />
        <h1 className="sr-only">Porfa</h1>
        <p className="mt-2 text-base font-semibold text-muted">Tú dile a Porfa.</p>
      </div>
      <ul className="flex flex-col gap-2.5">
        {puntos.map((p) => (
          <li key={p.t} className="g flex items-center gap-3 rounded-[22px] px-4 py-3">
            <span className="icon-tile" aria-hidden="true">✓</span>
            <span><span className="block text-[15px] font-bold leading-tight">{p.t}</span><span className="block text-[12.5px] text-muted">{p.d}</span></span>
          </li>
        ))}
      </ul>
      <div className="mt-6 flex flex-col gap-3">
        <Link className="btn w-full" href="/sign-up">Crear mi cuenta</Link>
        <Link className="btn btn-ghost w-full" href="/sign-in">Ya tengo cuenta</Link>
      </div>
    </main>
  );
}
