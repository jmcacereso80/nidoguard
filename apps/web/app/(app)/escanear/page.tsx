"use client";
import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import jsQR from "jsqr";
import { parseNidoUrl } from "@/lib/nidoUrl";
import { AppVersion } from "@/components/AppVersion";
import { Icon } from "@/components/Icon";
import { setPlateDraft } from "@/lib/plateDraft";

// Pide la camara trasera; si el celular o el navegador la rechazan (sin permiso no se reintenta),
// usa cualquier camara disponible.
async function openCamera(): Promise<MediaStream> {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw Object.assign(new Error("sin mediaDevices"), { name: "NoMediaDevices" });
  }
  try {
    return await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: "environment" } }, audio: false });
  } catch (e) {
    if ((e as Error).name === "NotAllowedError" || (e as Error).name === "SecurityError") throw e;
    return await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
  }
}

export default function Escanear() {
  const video = useRef<HTMLVideoElement>(null);
  const pick = useRef<HTMLInputElement>(null);
  const router = useRouter();
  const [err, setErr] = useState<string | null>(null);
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);

  // Solo muestra la camara. No decodifica en bucle: la lectura es al tocar el boton.
  useEffect(() => {
    let stream: MediaStream | null = null; let stopped = false;
    (async () => {
      try {
        stream = await openCamera();
        // Si el efecto ya se cancelo (React lo monta dos veces en desarrollo), apaga esta camara.
        if (stopped) { stream.getTracks().forEach((t) => t.stop()); return; }
        if (!video.current) return;
        video.current.srcObject = stream;
        await video.current.play();
        if (!stopped) setReady(true);
      } catch (e) {
        // Una ejecucion cancelada o un play() interrumpido por otra carga no es un error real.
        if (stopped || (e as Error).name === "AbortError") return;
        const name = (e as Error).name || "Error";
        const msg = name === "NotAllowedError"
          ? "Permiso de cámara denegado. Actívalo en Ajustes del iPhone para este navegador."
          : name === "NoMediaDevices" || name === "SecurityError"
            ? "Este navegador no puede usar la cámara en esta dirección. Abre la página con https."
            : "No pudimos abrir la cámara.";
        setErr(`${msg} (${name})`);
      }
    })();
    return () => { stopped = true; stream?.getTracks().forEach((t) => t.stop()); };
  }, []);

  function seguir(f: File) { setPlateDraft(f); router.push("/alta/nuevo"); }

  // Toma la foto del cuadro actual: es la placa del equipo. Si en la foto sale un QR de una etiqueta
  // de NidoGuard, abre esa etiqueta (quien ya tiene etiquetas sigue igual).
  function tomarFoto() {
    const v = video.current;
    if (!v || v.readyState < v.HAVE_ENOUGH_DATA) {
      setErr("La cámara aún no está lista. Espera un segundo y vuelve a intentar.");
      return;
    }
    setErr(null); setBusy(true);
    const canvas = document.createElement("canvas");
    canvas.width = v.videoWidth; canvas.height = v.videoHeight;
    const ctx = canvas.getContext("2d", { willReadFrequently: true })!;
    ctx.drawImage(v, 0, 0);
    const img = ctx.getImageData(0, 0, canvas.width, canvas.height);
    const code = jsQR(img.data, img.width, img.height);
    const path = code ? parseNidoUrl(code.data) : null;
    if (path && path.startsWith("/t/")) { router.push(path); return; }
    canvas.toBlob((b) => {
      if (!b) { setBusy(false); setErr("No pudimos tomar la foto. Inténtalo otra vez."); return; }
      seguir(new File([b], "placa.jpg", { type: "image/jpeg" }));
    }, "image/jpeg", 0.92);
  }

  return (
    <main className="fixed inset-0 overflow-hidden text-white" style={{ background: "radial-gradient(circle at 50% 30%, #0E3F66, #02264D 70%)" }}>
      <video ref={video} playsInline muted className="absolute inset-0 h-full w-full object-cover" />
      <div aria-hidden="true" className="absolute inset-x-0 top-0 h-40 bg-gradient-to-b from-[#02264D]/80 to-transparent" />
      <div aria-hidden="true" className="absolute inset-x-0 bottom-0 h-64 bg-gradient-to-t from-[#02264D]/90 to-transparent" />
      <AppVersion className="absolute inset-x-0 bottom-1 text-white/70" />
      <div className="absolute inset-x-0 top-0 mx-auto flex max-w-md items-center justify-between px-4 pt-6">
        <Link href="/inicio" aria-label="Cerrar" className="grid h-11 w-11 place-items-center rounded-full border border-white/30 bg-white/15 backdrop-blur-xl"><Icon name="x" size={20} /></Link>
        <h1 className="text-lg font-extrabold">Foto de la placa</h1>
        <span className="h-11 w-11" />
      </div>
      <div className="absolute inset-x-0 bottom-[190px] mx-auto flex max-w-md flex-col items-center gap-3 px-6 text-center">
        <p className="rounded-full border border-white/30 bg-white/15 px-5 py-2.5 text-[15px] font-bold backdrop-blur-xl">Apunta a la placa del equipo y toma la foto</p>
        <p className="text-[13px] font-semibold text-white/90">Es la etiqueta con marca, modelo y serie, casi siempre atrás o dentro de la puerta.</p>
        {err && <p role="alert" className="rounded-2xl bg-white/90 px-4 py-3 text-sm font-bold text-[var(--ng-danger)]">{err}</p>}
      </div>
      <input ref={pick} type="file" accept="image/*" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) seguir(f); }} />
      <div className="absolute inset-x-0 bottom-8 mx-auto flex max-w-md flex-col items-center gap-3">
        <button onClick={tomarFoto} disabled={!ready || busy} aria-label={ready ? "Tomar foto de la placa" : "Preparando cámara"}
          className="grid h-[82px] w-[82px] place-items-center rounded-full border-4 border-white disabled:opacity-50">
          <span className="block h-[62px] w-[62px] rounded-full bg-white" />
        </button>
        <p className="text-[13px] font-bold">{ready ? "Tomar foto" : "Preparando cámara…"}</p>
        <button type="button" onClick={() => pick.current?.click()} className="min-h-11 text-sm font-bold underline underline-offset-4">Elegir una foto de mi galería</button>
      </div>
    </main>
  );
}
