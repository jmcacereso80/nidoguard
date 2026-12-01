"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { Shell, Card, ErrorNote } from "@/components/Shell";
import { API_URL } from "@/lib/api";

type Info = { category: string; label: string };

async function llamar<T>(path: string, method: "GET" | "POST"): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { method, headers: { "Content-Type": "application/json" } });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(typeof data.detail === "string" ? data.detail : "No pudimos abrir este enlace. Inténtalo de nuevo.");
  return data as T;
}

/** Baja de un tipo de aviso por correo. Sin sesión. Abrir el enlace no cambia nada: la baja se aplica con el botón (POST), así las vistas previas no dan de baja a nadie. */
export default function Baja({ params }: { params: Promise<{ token: string }> }) {
  const { token } = use(params);
  const ruta = `/email/baja/${encodeURIComponent(token)}`;
  const [info, setInfo] = useState<Info | null>(null);
  const [hecho, setHecho] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { llamar<Info>(ruta, "GET").then(setInfo).catch((e) => setErr(e instanceof Error ? e.message : "Error")); }, [ruta]);

  async function darDeBaja() {
    setBusy(true); setErr(null);
    try { await llamar(ruta, "POST"); setHecho(true); }
    catch (e) { setErr(e instanceof Error ? e.message : "Error"); }
    finally { setBusy(false); }
  }

  return (
    <Shell title="Avisos por correo">
      <Card>
        {hecho ? (
          <>
            <p className="text-[16px] font-extrabold text-ink">Listo, ya no te escribiremos esto.</p>
            <p className="mt-1 text-[13.5px] leading-snug text-muted">Seguirás recibiendo los correos de tus servicios y de tu cuenta, porque son parte de lo que pides. Puedes volver a activar estos avisos cuando quieras desde la app.</p>
            <Link href="/hogar/avisos" className="btn btn-ghost mt-4 w-full">Ver mis avisos</Link>
          </>
        ) : info ? (
          <>
            <p className="text-[16px] font-extrabold text-ink">¿Dejar de recibir {info.label}?</p>
            <p className="mt-1 text-[13.5px] leading-snug text-muted">No cambia nada más: los correos de tus servicios y de tu cuenta se siguen enviando.</p>
            <button type="button" className="btn mt-4 w-full" disabled={busy} onClick={darDeBaja}>{busy ? "Un momento…" : "Sí, darme de baja"}</button>
          </>
        ) : !err && <p className="text-muted">Un momento…</p>}
        <ErrorNote text={err} />
      </Card>
    </Shell>
  );
}
