"use client";
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Shell, ErrorNote } from "@/components/Shell";
import { Icon } from "@/components/Icon";
import { Chip } from "@/components/servicios/ui";
import { ApiError, Asset, useApi } from "@/lib/api";
import { Tecnico, TecnicoForm, TEXTO_CONFIANZA, telefonoBonito, useTecnicos } from "@/lib/trusted";

const VACIO: TecnicoForm = { name: "", phone: "", is_whatsapp: true, asset_ids: [] };

function Editor({ inicial, id, assets, onClose }: { inicial: TecnicoForm; id: string | null; assets: Asset[]; onClose: () => void }) {
  const api = useApi();
  const qc = useQueryClient();
  const [f, setF] = useState<TecnicoForm>(inicial);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [quitar, setQuitar] = useState(false);
  const guardar = async () => {
    setBusy(true); setErr(null);
    try {
      await api(id ? `/trusted-providers/${id}` : "/trusted-providers", { method: id ? "PATCH" : "POST", body: JSON.stringify(f) });
      await qc.invalidateQueries({ queryKey: ["trusted"] });
      onClose();
    } catch (e) { setErr(e instanceof ApiError ? e.message : "No pudimos guardarlo. Inténtalo de nuevo."); } finally { setBusy(false); }
  };
  const borrar = async () => {
    setBusy(true); setErr(null);
    try { await api(`/trusted-providers/${id}`, { method: "DELETE" }); await qc.invalidateQueries({ queryKey: ["trusted"] }); onClose(); }
    catch (e) { setErr(e instanceof ApiError ? e.message : "No pudimos quitarlo."); } finally { setBusy(false); }
  };
  const alterna = (aid: string) => setF((x) => ({ ...x, asset_ids: x.asset_ids.includes(aid) ? x.asset_ids.filter((y) => y !== aid) : [...x.asset_ids, aid] }));
  const campo = "mt-1 block min-h-12 w-full rounded-[16px] border border-navy/15 bg-white/80 px-3.5 text-[15px] font-bold text-ink";
  return (
    <section className="g mt-3 rounded-[28px] p-4">
      <h2 className="text-[16.5px] font-extrabold">{id ? "Editar técnico" : "Agregar técnico de confianza"}</h2>
      <label className="mt-3 block text-[13px] font-bold">Nombre
        <input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} autoComplete="off" placeholder="Ej. Don Chuy, el del aire" className={campo} /></label>
      <label className="mt-3 block text-[13px] font-bold">Teléfono (10 dígitos)
        <input value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} inputMode="tel" autoComplete="off" placeholder="55 1234 5678" className={campo} /></label>
      <p className="mt-3 text-[13px] font-bold">¿Cómo contesta?</p>
      <div role="radiogroup" aria-label="Cómo contesta" className="mt-1 grid grid-cols-2 gap-2">
        {[{ v: true, t: "WhatsApp" }, { v: false, t: "Línea normal" }].map((o) => (
          <button key={o.t} type="button" role="radio" aria-checked={f.is_whatsapp === o.v} onClick={() => setF({ ...f, is_whatsapp: o.v })}
            className={`min-h-12 rounded-[18px] text-[14.5px] font-extrabold ${f.is_whatsapp === o.v ? "gd" : "g text-navy"}`}>{o.t}</button>
        ))}
      </div>
      <p className="mt-4 text-[13px] font-bold">¿Qué equipos te arregla?</p>
      <p className="text-[12.5px] text-muted">Si no marcas ninguno, lo ofrecemos para todos tus equipos.</p>
      <ul className="mt-1.5 flex flex-col gap-1.5">
        {assets.map((a) => (
          <li key={a.id}><label className="flex min-h-11 items-center gap-3 rounded-[16px] px-1">
            <input type="checkbox" checked={f.asset_ids.includes(a.id)} onChange={() => alterna(a.id)} className="h-[22px] w-[22px] flex-none accent-[#183B56]" />
            <span className="text-[14.5px] font-semibold">{a.name}</span></label></li>
        ))}
        {assets.length === 0 && <li className="text-[13px] text-muted">Aún no tienes equipos dados de alta.</li>}
      </ul>
      <ErrorNote text={err} />
      <div className="mt-4 flex flex-col gap-2">
        <button type="button" className="btn" disabled={busy || f.name.trim().length < 2 || f.phone.replace(/\D/g, "").length < 10} onClick={guardar}>{id ? "Guardar cambios" : "Guardar técnico"}</button>
        <button type="button" className="btn btn-ghost" disabled={busy} onClick={onClose}>Cancelar</button>
        {id && (quitar
          ? <button type="button" className="btn btn-ghost !text-[var(--ng-danger)]" disabled={busy} onClick={borrar}>Sí, quitar a este técnico</button>
          : <button type="button" className="min-h-11 text-[13.5px] font-extrabold text-[var(--ng-danger)]" onClick={() => setQuitar(true)}>Quitar técnico</button>)}
      </div>
    </section>
  );
}

export default function MisTecnicos() {
  const api = useApi();
  const t = useTecnicos();
  const assets = useQuery({ queryKey: ["assets"], queryFn: () => api<Asset[]>("/assets") });
  const [editando, setEditando] = useState<string | "nuevo" | null>(null);
  const lista = t.data?.providers ?? [];
  const max = t.data?.max ?? 10;
  const nombreDe = (id: string) => assets.data?.find((a) => a.id === id)?.name;
  const actual: Tecnico | undefined = lista.find((x) => x.id === editando);
  return (
    <Shell title="Mis técnicos de confianza" subtitle="Los que ya conoces" back="/hogar" nav="inicio">
      <p className="mx-1 text-[13.5px] leading-snug text-muted">{TEXTO_CONFIANZA}</p>
      {editando && (editando === "nuevo" || actual) ? (
        <Editor key={editando} id={editando === "nuevo" ? null : editando} assets={assets.data ?? []} onClose={() => setEditando(null)}
          inicial={actual ? { name: actual.name, phone: actual.phone, is_whatsapp: actual.is_whatsapp, asset_ids: actual.asset_ids } : VACIO} />
      ) : (
        <div className="mt-3 flex flex-col gap-2.5">
          {t.isLoading && <p className="text-sm text-muted">Cargando…</p>}
          {lista.map((x) => (
            <div key={x.id} className="g flex items-start gap-3 rounded-[26px] p-3.5">
              <span aria-hidden className="icon-tile"><Icon name="wrench" size={22} /></span>
              <span className="min-w-0 flex-1">
                <span className="block text-[16px] font-extrabold">{x.name}</span>
                <span className="block text-[13.5px] font-semibold">{telefonoBonito(x.phone)}</span>
                <span className="mt-1.5 flex flex-wrap gap-1.5">
                  <Chip tone={x.is_whatsapp ? "green" : "gray"} icon="phone">{x.is_whatsapp ? "WhatsApp" : "Línea normal"}</Chip>
                  {x.asset_ids.length === 0 ? <Chip tone="blue">Todos tus equipos</Chip>
                    : x.asset_ids.map((id) => nombreDe(id)).filter(Boolean).map((n) => <Chip key={n} tone="blue">{n}</Chip>)}
                </span>
              </span>
              <button type="button" onClick={() => setEditando(x.id)} aria-label={`Editar a ${x.name}`} className="g grid h-11 w-11 flex-none place-items-center rounded-full text-navy"><Icon name="pencil" size={19} stroke={2.2} /></button>
            </div>
          ))}
          {!t.isLoading && lista.length === 0 && <div className="g rounded-[26px] p-5 text-sm text-muted">Todavía no agregas a nadie. Cuando pidas una cotización podrás elegirlo a él.</div>}
          {lista.length < max && (
            <button type="button" onClick={() => setEditando("nuevo")} className="flex min-h-[60px] items-center justify-center gap-2 rounded-[26px] border-2 border-dashed border-[rgba(24,59,86,.28)] text-[14.5px] font-extrabold text-navy">
              <Icon name="plus" size={19} stroke={2.4} />Agregar técnico</button>
          )}
        </div>
      )}
    </Shell>
  );
}
