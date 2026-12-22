"use client";
import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Error as Aviso, Etiqueta, boton, campo } from "@/components/porfa/ui";
import { Me, useApi } from "@/lib/api";
import { quitarLada } from "@/lib/micasa";

/** Hoja para pedir, sin salirse de la reservación, lo que los lugares piden: nombre con apellidos y teléfono. */
export function DatosReservaHoja({ me, onGuardado, onCerrar }: { me?: Me; onGuardado: () => void; onCerrar: () => void }) {
  const api = useApi();
  const qc = useQueryClient();
  const [f, setF] = useState({ first_name: "", last_name: "", phone: "" });
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { if (me) setF({ first_name: me.user.first_name ?? "", last_name: me.user.last_name ?? "", phone: quitarLada(me.user.phone) }); }, [me]);
  const guardar = useMutation({
    mutationFn: () => api("/me/profile", { method: "PUT", body: JSON.stringify({ first_name: f.first_name.trim(), last_name: f.last_name.trim() || null, phone: f.phone.trim() || null }) }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["me"] }); onGuardado(); },
    onError: (e: unknown) => setError(e instanceof Error ? e.message : "No pude guardar. Inténtalo de nuevo."),
  });
  const listo = f.first_name.trim().length > 0 && f.last_name.trim().length > 0 && f.phone.replace(/\D/g, "").length >= 10;
  return (
    <div className="fixed inset-0 z-[60] flex items-end bg-[#12263F]/40" role="dialog" aria-modal="true" aria-label="Tus datos para reservar" onClick={onCerrar}>
      <div className="mx-auto w-full max-w-md rounded-t-[28px] bg-[#FBFCFE] px-5 pb-8 pt-5" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-[24px] font-bold leading-tight">Tus datos para reservar</h2>
        <p className="mt-1 text-[14px] text-[#4A5B73]">Los lugares piden nombre completo y teléfono de quien reserva. Lo pones una vez y Porfa lo usa en tus reservaciones.</p>
        <div className="mt-4 flex flex-col gap-3">
          <label className="block"><Etiqueta>Nombre</Etiqueta><input className={campo} autoComplete="given-name" value={f.first_name} onChange={(e) => setF({ ...f, first_name: e.target.value })} /></label>
          <label className="block"><Etiqueta>Apellidos</Etiqueta><input className={campo} autoComplete="family-name" value={f.last_name} onChange={(e) => setF({ ...f, last_name: e.target.value })} /></label>
          <label className="block"><Etiqueta>Tu celular (10 dígitos)</Etiqueta><input className={campo} inputMode="tel" autoComplete="tel-national" placeholder="55 1234 5678" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} /></label>
        </div>
        <Aviso texto={error} />
        <button className={`${boton} mt-4`} disabled={!listo || guardar.isPending} onClick={() => { setError(null); guardar.mutate(); }}>Guardar y seguir</button>
        <button type="button" className="mt-1 flex h-11 w-full items-center justify-center text-[14px] font-extrabold text-[#4A5B73]" onClick={onCerrar}>Ahora no</button>
      </div>
    </div>
  );
}
