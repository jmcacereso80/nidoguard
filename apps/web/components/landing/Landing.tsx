"use client";
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";
import { Logo } from "@/components/Logo";

const APP = "https://app.nidoguard.com";
const REGISTRO = `${APP}/sign-up`;
const CONTACTO = "mailto:hola@nidoguard.com";

/* ---------- Datos de muestra (iguales al mockup) ---------- */
type Item = [number, string, string];
const HISTORIAL: Record<string, { name: string; items: Item[] }> = {
  lav: { name: "lavadora", items: [
    [0, "Registrada con una foto", "Datos del fabricante guardados"],
    [0, "Manual de su modelo", "Guardado, con los cuidados que pide"],
    [0, "Factura y garantía", "Subidas desde una foto"],
    [1, "Limpieza de la tina", "Hecha por ti, con fecha"],
    [3, "Cambio de bomba de drenado", "Servicio técnico, con factura y fotos"],
    [4, "Limpieza de la tina", "Hecha por ti, con fecha"],
    [6, "Revisión de mangueras", "Hecha por ti, con fecha"] ] },
  ref: { name: "refrigerador", items: [
    [0, "Registrado con una foto", "Datos del fabricante guardados"],
    [0, "Manual de su modelo", "Guardado, con los cuidados que pide"],
    [0, "Factura y garantía", "Subidas desde una foto"],
    [1, "Limpieza del condensador", "Hecha por ti, con fecha"],
    [2, "Cambio del filtro de agua", "Con fecha y recordatorio del siguiente"],
    [4, "Revisión del sello de la puerta", "Hecha por ti, con fecha"],
    [5, "Cambio del ventilador", "Servicio técnico, con factura y fotos"] ] },
  aire: { name: "minisplit", items: [
    [0, "Registrado con una foto", "Datos del fabricante guardados"],
    [0, "Manual de su modelo", "Guardado, con los cuidados que pide"],
    [0, "Factura y garantía", "Subidas desde una foto"],
    [1, "Limpieza de filtros", "Hecha por ti, con fecha"],
    [2, "Mantenimiento con técnico", "Con factura y fotos"],
    [3, "Revisión de la carga de gas", "Servicio técnico, con factura"],
    [5, "Limpieza de filtros", "Hecha por ti, con fecha"] ] },
  boiler: { name: "boiler", items: [
    [0, "Registrado con una foto", "Datos del fabricante guardados"],
    [0, "Manual de su modelo", "Guardado, con los cuidados que pide"],
    [0, "Factura y garantía", "Subidas desde una foto"],
    [1, "Revisión de la válvula de seguridad", "Hecha por ti, con fecha"],
    [3, "Limpieza de sarro", "Servicio técnico, con factura"],
    [5, "Cambio de la válvula", "Servicio técnico, con factura y fotos"] ] },
  tv: { name: "televisor", items: [
    [0, "Registrado con una foto", "Datos del fabricante guardados"],
    [0, "Manual de su modelo", "Guardado, con los cuidados que pide"],
    [0, "Factura y garantía", "Subidas desde una foto"],
    [1, "Actualización de software", "Con fecha"],
    [3, "Limpieza de ventilación", "Hecha por ti, con fecha"],
    [6, "Cambio de la fuente de poder", "Servicio técnico, con factura y fotos"] ] },
};
const DEVS = [
  { name: "Lavadora", plate: "lavadora, modelo XJ-4821", place: "el Área de lavado" },
  { name: "Refrigerador", plate: "refrigerador, modelo RF-3320", place: "la Cocina" },
  { name: "Minisplit", plate: "minisplit, modelo MS-1205", place: "la Recámara" },
  { name: "Boiler", plate: "boiler, modelo BL-0830", place: "el Patio" },
  { name: "Televisor", plate: "televisor, modelo TV-5521", place: "la Sala" },
];

/* ---------- Piezas pequeñas ---------- */
const svgBase = { "aria-hidden": true, fill: "none", stroke: "currentColor", strokeLinecap: "round", strokeLinejoin: "round", style: { flex: "none" } } as const;
const Check = ({ size = 18, sw = 3 }: { size?: number; sw?: number }) => (
  <svg {...svgBase} width={size} height={size} viewBox="0 0 24 24" strokeWidth={sw}><path d="m5 12 5 5 9-10" /></svg>
);
const Bell = () => (
  <svg {...svgBase} width={18} height={18} viewBox="0 0 24 24" strokeWidth={2.2}><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" /><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0" /></svg>
);
const Tag = () => (
  <svg {...svgBase} width={22} height={22} viewBox="0 0 24 24" strokeWidth={2.2}><path d="M3 12V4h8l10 10-8 8z" /><circle cx="7.5" cy="8.5" r="1.3" /></svg>
);
const Headset = () => (
  <svg {...svgBase} width={22} height={22} viewBox="0 0 24 24" strokeWidth={2.2}><path d="M3 14v-2a9 9 0 0 1 18 0v2" /><path d="M21 15a2 2 0 0 1-2 2h-1v-5h1a2 2 0 0 1 2 2zM3 15a2 2 0 0 0 2 2h1v-5H5a2 2 0 0 0-2 2z" /></svg>
);
const Spark = ({ size = 22 }: { size?: number }) => (
  <svg {...svgBase} width={size} height={size} viewBox="0 0 24 24" strokeWidth={2.2}><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z" /><path d="M19 17v4M17 19h4" /></svg>
);

function Blob({ style, color }: { style: CSSProperties; color: string }) {
  return <div aria-hidden="true" style={{ position: "absolute", borderRadius: "50%", background: `radial-gradient(circle,${color},${color.replace(/[\d.]+\)$/, "0)")} 68%)`, ...style }} />;
}
const H2: CSSProperties = { position: "relative", margin: 0, fontSize: 34, lineHeight: 1.08, fontWeight: 800, letterSpacing: "-1.1px" };
const LEAD: CSSProperties = { position: "relative", margin: "14px 0 0", fontSize: 16.5, lineHeight: 1.5, color: "#3B5163", maxWidth: "36ch" };
const NOTA: CSSProperties = { position: "relative", margin: "10px 4px 0", fontSize: 12.5, color: "#526574" };

function Lista({ items, color = "#183B56", gap = 10, size = 14.5 }: { items: ReactNode[]; color?: string; gap?: number; size?: number }) {
  return (
    <ul style={{ listStyle: "none", margin: "16px 0 0", padding: 0, display: "flex", flexDirection: "column", gap }}>
      {items.map((t, i) => (
        <li key={i} style={{ display: "flex", gap: 10, alignItems: "flex-start", fontSize: size, lineHeight: 1.4 }}>
          <span style={{ color, marginTop: 1 }}><Check /></span><span>{t}</span>
        </li>
      ))}
    </ul>
  );
}

function Mantenimiento() {
  const filas = [
    { m: "DIC", d: "04", t: "Limpiar filtros del minisplit", u: "Recámara", on: true },
    { m: "ENE", d: "15", t: "Revisar el boiler", u: "Azotea", on: false },
    { m: "MAR", d: "02", t: "Limpiar la tina de la lavadora", u: "Cuarto de lavado", on: false },
  ];
  return (
    <section id="mantenimiento" style={{ position: "relative", padding: "8px 20px 56px" }}>
      <Blob color="rgba(193,139,88,.35)" style={{ top: 60, right: -160, width: 400, height: 400 }} />
      <h2 style={H2}>Cada mantenimiento, en su fecha.</h2>
      <p style={LEAD}>El calendario de cuidados de cada equipo, según su marca y modelo. Te avisamos a tiempo y pides la visita con un toque.</p>
      <div className="gs" style={{ position: "relative", marginTop: 22, borderRadius: 30, padding: "8px 18px" }}>
        {filas.map((f, i) => (
          <div key={f.t} style={{ display: "flex", alignItems: "center", gap: 12, minHeight: 72, borderBottom: i < 2 ? "1px solid rgba(24,59,86,.1)" : undefined }}>
            <span aria-hidden="true" style={{ flex: "none", width: 46, padding: "6px 0", borderRadius: 14, background: f.on ? "#183B56" : "#E4EDF4", color: f.on ? "#fff" : "#183B56", textAlign: "center", lineHeight: 1.1 }}>
              <span style={{ display: "block", fontSize: 11.5, fontWeight: 700 }}>{f.m}</span><span style={{ display: "block", fontSize: 19, fontWeight: 800 }}>{f.d}</span>
            </span>
            <span style={{ flex: 1, minWidth: 0 }}>
              <span style={{ display: "block", fontSize: 15, fontWeight: 800 }}>{f.t}</span>
              <span style={{ display: "block", fontSize: 13, color: "#526574", marginTop: 1 }}>{f.u}</span>
            </span>
          </div>
        ))}
      </div>
      <ul style={{ position: "relative", listStyle: "none", margin: "18px 4px 0", padding: 0, display: "flex", flexDirection: "column", gap: 11 }}>
        {["Un solo calendario para todos tus equipos.", "Aviso antes de cada fecha, por correo o por WhatsApp.", "Cada servicio hecho se suma al historial del equipo."].map((t) => (
          <li key={t} style={{ display: "flex", gap: 10, alignItems: "flex-start", fontSize: 15, lineHeight: 1.4 }}><span style={{ color: "#183B56", marginTop: 1 }}><Check /></span>{t}</li>
        ))}
      </ul>
      <div style={{ position: "relative", margin: "12px 4px 0", fontSize: 12.5, color: "#526574" }}>Ejemplo con datos de muestra.</div>
    </section>
  );
}

const ICONOS_EQ: Record<string, ReactNode> = {
  lav: <><rect x="3" y="2" width="18" height="20" rx="3" /><circle cx="12" cy="13" r="5" /><path d="M7 6h.01M11 6h.01" /></>,
  ref: <><rect x="5" y="2" width="14" height="20" rx="3" /><path d="M5 10h14M9 6v1.5M9 13v3" /></>,
  aire: <><rect x="3" y="4" width="18" height="8" rx="2" /><path d="M7 16c0 2-1 3-1 4M12 16c0 2-1 3-1 4M17 16c0 2-1 3-1 4" /></>,
  boiler: <path d="M12 3s6 6.5 6 11a6 6 0 0 1-12 0c0-4.5 6-11 6-11z" />,
  tv: <><rect x="3" y="5" width="18" height="12" rx="2" /><path d="M8 21h8M12 17v4" /></>,
};
const NOMBRES_EQ: [string, string][] = [["lav", "Lavadora"], ["ref", "Refrigerador"], ["aire", "Minisplit"], ["boiler", "Boiler"], ["tv", "Televisor"]];

function Historial() {
  const [eq, setEq] = useState("lav");
  const [years, setYears] = useState(4);
  const cur = HISTORIAL[eq];
  const items = cur.items.map((it) => ({ ...it, on: it[0] <= years }));
  const n = items.filter((x) => x.on).length;
  const pct = (years / 8) * 100;
  return (
    <section id="historial" style={{ position: "relative", padding: "8px 20px 56px" }}>
      <div style={{ position: "relative", fontSize: 19, fontWeight: 800, lineHeight: 1.25, maxWidth: "26ch" }}>Así quedaría el historial de tus equipos</div>
      <div style={{ position: "relative", marginTop: 4, fontSize: 14.5, color: "#3B5163" }}>Toca el que tienes en casa.</div>
      <div style={{ position: "relative", marginTop: 12, display: "flex", flexWrap: "wrap", gap: 8 }}>
        {NOMBRES_EQ.map(([k, label]) => {
          const on = eq === k;
          return (
            <button key={k} aria-pressed={on} onClick={() => setEq(k)} style={{ height: 44, padding: "0 16px", borderRadius: 22, display: "flex", alignItems: "center", gap: 8, fontSize: 14.5, fontWeight: 700, cursor: "pointer", background: on ? "#183B56" : "rgba(255,255,255,.62)", color: on ? "#fff" : "#183B56", border: `1px solid ${on ? "#183B56" : "rgba(255,255,255,.9)"}` }}>
              <svg {...svgBase} width={18} height={18} viewBox="0 0 24 24" strokeWidth={2}>{ICONOS_EQ[k]}</svg>{label}
            </button>
          );
        })}
      </div>
      <div className="gs" style={{ position: "relative", marginTop: 20, borderRadius: 32, padding: "20px 18px 18px" }}>
        <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 12 }}>
          <div style={{ fontSize: 22, fontWeight: 800, letterSpacing: "-.4px" }}>Historial de tu {cur.name}</div>
          <div style={{ fontSize: 13, fontWeight: 700, color: "#526574", whiteSpace: "nowrap" }}>{years === 0 ? "Recién registrado" : years === 1 ? "1 año en casa" : `${years} años en casa`}</div>
        </div>
        <label htmlFor="anios" style={{ display: "block", marginTop: 14, fontSize: 14, fontWeight: 700, color: "#3B5163" }}>Mueve la barra y mira cómo se va llenando con los años</label>
        <div className="sl" style={{ position: "relative", height: 48, marginTop: 2 }}>
          <div aria-hidden="true" style={{ position: "absolute", left: 0, right: 0, top: 21, height: 6, borderRadius: 3, background: "rgba(24,59,86,.15)" }} />
          <div aria-hidden="true" style={{ position: "absolute", left: 0, top: 21, height: 6, borderRadius: 3, background: "#183B56", width: `${pct}%` }} />
          <div className="th" aria-hidden="true" style={{ position: "absolute", top: 10, width: 28, height: 28, borderRadius: "50%", background: "#FBF8F3", border: "3px solid #183B56", boxShadow: "0 4px 10px rgba(24,59,86,.3)", left: `calc(${pct}% - ${(years / 8) * 28}px)` }} />
          <input id="anios" type="range" min={0} max={8} step={1} value={years} onChange={(e) => setYears(Number(e.target.value))} aria-label="Años en casa" aria-valuetext={years === 1 ? "1 año" : `${years} años`} style={{ position: "absolute", inset: 0, width: "100%", height: "100%", margin: 0, opacity: 0, cursor: "pointer" }} />
        </div>
        <div aria-hidden="true" style={{ display: "flex", justifyContent: "space-between", marginTop: -2, fontSize: 12.5, fontWeight: 700, color: "#526574" }}><span>Día 1</span><span>Año 4</span><span>Año 8</span></div>
        <div style={{ marginTop: 6, display: "flex", flexDirection: "column", gap: 14 }}>
          {items.map((it, i) => (
            <div key={i} style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
              <span aria-hidden="true" style={{ flex: "none", width: 24, height: 24, marginTop: 1, borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", color: "#fff", background: it.on ? "#183B56" : "transparent", border: it.on ? "1.5px solid #183B56" : "1.5px dashed rgba(24,59,86,.4)", transition: "background .35s ease" }}><Check size={14} /></span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 15, fontWeight: 700, lineHeight: 1.3, color: it.on ? "#102B40" : "#4F6272" }}>{it[1]}</div>
                <div style={{ marginTop: 1, fontSize: 13, lineHeight: 1.4, color: it.on ? "#526574" : "#5F7080" }}>{it[2]}</div>
              </div>
              <div style={{ flex: "none", fontSize: 12.5, fontWeight: 700, color: it.on ? "#526574" : "#5F7080" }}>{(it[0] === 0 ? "Día 1" : `Año ${it[0]}`) + (it.on ? "" : " · aún no")}</div>
            </div>
          ))}
        </div>
        <div style={{ marginTop: 18, paddingTop: 16, borderTop: "1px solid rgba(24,59,86,.12)" }}>
          <div style={{ fontSize: 17, fontWeight: 800 }}>{n === 1 ? "1 cosa guardada, con fecha" : `${n} cosas guardadas, con fecha`}</div>
          <div style={{ marginTop: 3, fontSize: 14, lineHeight: 1.45, color: "#3B5163" }}>{years >= 5 ? "Al venderlo enseñas todo esto y pides un mejor precio con pruebas." : "Todo queda guardado para cuando toque cuidarlo o venderlo."}</div>
          <a href="#comprador" style={{ marginTop: 6, minHeight: 44, display: "inline-flex", alignItems: "center", gap: 6, fontSize: 14.5, fontWeight: 800, color: "#183B56", textDecoration: "underline", textUnderlineOffset: 4 }}>
            Ver cómo lo ve quien lo compra <svg {...svgBase} width={16} height={16} viewBox="0 0 24 24" strokeWidth={2.4}><path d="m9 6 6 6-6 6" /></svg>
          </a>
        </div>
      </div>
      <div style={NOTA}>Ejemplo con datos de muestra.</div>
    </section>
  );
}

function Registro() {
  const [scan, setScan] = useState(0);
  const [dev, setDev] = useState(0);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);
  useEffect(() => () => timers.current.forEach(clearTimeout), []);
  const limpiar = () => { timers.current.forEach(clearTimeout); timers.current = []; };
  const iniciar = () => {
    limpiar();
    setScan(1);
    timers.current = [900, 1700, 2500, 3000].map((ms, i) => setTimeout(() => setScan(i + 2), ms));
  };
  const d = DEVS[dev];
  const last = dev >= DEVS.length - 1;
  const hecho = scan >= 5 ? dev + 1 : dev;
  const paso = (k: number): CSSProperties => ({ display: "flex", gap: 12, alignItems: "center", opacity: scan >= k ? 1 : 0, transform: `translateY(${scan >= k ? 0 : 8}px)`, transition: "all .4s ease" });
  return (
    <section id="registro" style={{ position: "relative", padding: "20px 20px 56px" }}>
      <Blob color="rgba(115,153,181,.4)" style={{ top: 80, left: -160, width: 380, height: 380 }} />
      <h2 style={H2}>Toma una foto. Listo.</h2>
      <p style={LEAD}>Le tomas una foto a la etiqueta del fabricante del equipo. Tú pones el nombre y dónde está; los datos de la etiqueta los leemos nosotros.</p>
      <div className="g" style={{ position: "relative", marginTop: 24, borderRadius: 32, padding: "22px 18px 20px" }}>
        <div style={{ position: "relative", height: 190, borderRadius: 24, background: "linear-gradient(145deg,#DCE3E8,#A9B8C4)", padding: "22px 20px", overflow: "hidden" }}>
          <div aria-hidden="true" style={{ display: "flex", flexDirection: "column", gap: 11 }}>
            {[["62%", .38], ["84%", .28], ["48%", .28], ["70%", .22]].map(([w, o], i) => <span key={i} style={{ display: "block", height: 7, width: w as string, borderRadius: 4, background: `rgba(16,43,64,${o})` }} />)}
          </div>
          <div style={{ position: "absolute", right: 22, bottom: 20, width: 96, height: 96 }}>
            {(scan === 1 || scan === 2) && <span className="ring" aria-hidden="true" style={{ position: "absolute", inset: 0, borderRadius: 24, border: "3px solid #C18B58" }} />}
            <span aria-hidden="true" style={{ position: "absolute", inset: 0, borderRadius: 24, background: "#FBF8F3", boxShadow: "0 10px 22px rgba(24,59,86,.28)", border: "2px solid #C18B58" }} />
            <svg aria-hidden="true" width={44} height={44} viewBox="0 0 24 24" fill="none" stroke="#183B56" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" style={{ position: "absolute", left: 26, top: 26 }}><path d="M4 8h3l2-3h6l2 3h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z" /><circle cx="12" cy="13" r="3.5" /></svg>
          </div>
        </div>
        {scan === 0 && (
          <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: 10 }}>
            <button onClick={iniciar} className="gd" style={{ width: "100%", height: 56, borderRadius: 28, display: "flex", alignItems: "center", justifyContent: "center", gap: 10, fontSize: 16, fontWeight: 800, cursor: "pointer" }}>
              <svg {...svgBase} width={20} height={20} viewBox="0 0 24 24" strokeWidth={2.2}><path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2" /><path d="M7 12h10" /></svg>Tomar la foto
            </button>
            <p style={{ margin: 0, textAlign: "center", fontSize: 12.5, color: "#526574" }}>Demostración con datos de muestra.</p>
          </div>
        )}
        <div style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 12 }} aria-live="polite">
          <div style={paso(2)}><span aria-hidden="true" style={{ color: "#183B56" }}><Check size={20} /></span><span style={{ fontSize: 15, fontWeight: 700 }}>Foto recibida</span></div>
          <div style={paso(3)}><span aria-hidden="true" style={{ color: "#183B56" }}><Check size={20} /></span><span style={{ fontSize: 15, fontWeight: 700 }}>Datos del fabricante leídos: {d.plate}</span></div>
          <div style={paso(4)}><span aria-hidden="true" style={{ color: "#183B56" }}><Check size={20} /></span><span style={{ fontSize: 15, fontWeight: 700 }}>Número de identificación guardado</span></div>
          <div style={paso(5)}><span aria-hidden="true" style={{ color: "#183B56" }}><svg {...svgBase} width={20} height={20} viewBox="0 0 24 24" strokeWidth={2.4}><path d="m3 10 9-7 9 7v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1z" /></svg></span><span style={{ fontSize: 15, fontWeight: 700 }}>En {d.place}, la ubicación que tú elegiste</span></div>
        </div>
        {(scan >= 5 || dev > 0) && (
          <div style={{ marginTop: 16, paddingTop: 14, borderTop: "1px solid rgba(24,59,86,.12)" }}>
            <div style={{ fontSize: 17, fontWeight: 800 }}>{hecho} {hecho === 1 ? "equipo registrado" : "equipos registrados"}</div>
            <div style={{ marginTop: 10, display: "flex", flexWrap: "wrap", gap: 8 }}>
              {DEVS.slice(0, hecho).map((x) => (
                <span key={x.name} style={{ height: 34, padding: "0 12px", borderRadius: 17, display: "flex", alignItems: "center", gap: 6, fontSize: 13.5, fontWeight: 700, background: "#E4EDF4", color: "#183B56" }}><Check size={14} />{x.name}</span>
              ))}
            </div>
            {scan >= 5 && (
              <>
                <p style={{ margin: "12px 0 0", fontSize: 14, lineHeight: 1.5, color: "#3B5163" }}>La ubicación se queda fija mientras sigues: tomas la foto, nombras y pasas al siguiente.</p>
                <button onClick={() => { limpiar(); setScan(0); setDev(last ? 0 : dev + 1); }} className="gd" style={{ marginTop: 10, width: "100%", height: 52, borderRadius: 26, fontSize: 15, fontWeight: 800, cursor: "pointer" }}>{last ? "Volver a empezar" : "Registrar otro equipo"}</button>
              </>
            )}
          </div>
        )}
      </div>
    </section>
  );
}

function Camino() {
  const [open, setOpen] = useState(0);
  const pasos = [
    { icon: <Tag />, titulo: "Registrar y cuidar", chip: "Disponible hoy", chipS: { background: "#BFE3CB", color: "#0F3B24" }, line: "solid" },
    { icon: <Headset />, titulo: "Resolver sin empezar de cero", chip: "Muy pronto", chipS: { background: "#CFE0EE", color: "#183B56" }, line: "dashed" },
    { icon: <Spark />, titulo: "Valorar y revender", chip: "En camino", chipS: { background: "#F1D9BF", color: "#6B3F17" }, line: "" },
  ];
  const nd = (k: number): CSSProperties => open === k
    ? { background: "linear-gradient(145deg,#E3B98C,#C18B58)", border: "2px solid #F0D2AE", boxShadow: "0 0 0 6px rgba(193,139,88,.25),0 0 28px rgba(193,139,88,.55)" }
    : { background: "rgba(255,255,255,.08)", border: "2px solid rgba(255,255,255,.45)" };
  const cd = (k: number): CSSProperties => open === k
    ? { background: "rgba(255,255,255,.17)", border: "1px solid rgba(255,255,255,.4)", boxShadow: "0 14px 34px rgba(0,0,0,.25)" }
    : { background: "rgba(255,255,255,.08)", border: "1px solid rgba(255,255,255,.2)" };
  const aviso = (
    <a href={`${CONTACTO}?subject=${encodeURIComponent("Avísame cuando llegue")}`} style={{ marginTop: 14, width: "100%", height: 52, borderRadius: 26, display: "flex", alignItems: "center", justifyContent: "center", gap: 8, fontSize: 15, fontWeight: 800, background: "transparent", border: "2px solid rgba(255,255,255,.7)", color: "#fff" }}><Bell />Avísame cuando llegue</a>
  );
  const cuerpo: ReactNode[] = [
    <div key={0} style={{ padding: "0 16px 18px" }}>
      <div style={{ display: "flex", flexDirection: "column", gap: 12, fontSize: 15, lineHeight: 1.4, color: "rgba(255,255,255,.92)" }}>
        {["Cada equipo con su expediente y su historial", "Manual, garantía y facturas guardados", "Avisos de qué cuidar y cuándo"].map((t) => (
          <div key={t} style={{ display: "flex", gap: 10, alignItems: "flex-start" }}><span style={{ color: "#E3B98C", marginTop: 1 }}><Check /></span><span>{t}</span></div>
        ))}
      </div>
      <a href={REGISTRO} style={{ marginTop: 16, height: 52, borderRadius: 26, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 15.5, fontWeight: 800, background: "#F6F2EC", color: "#183B56", boxShadow: "0 10px 24px rgba(0,0,0,.25)" }}>Empezar gratis</a>
    </div>,
    <div key={1} style={{ padding: "0 16px 18px" }}>
      <p style={{ margin: 0, fontSize: 15, lineHeight: 1.45, color: "rgba(255,255,255,.92)" }}>Cuando algo falla, un concierge llama al técnico, compara cotizaciones y agenda por ti. Ya sabe qué equipo es y qué se le hizo antes.</p>
      <div style={{ marginTop: 12, padding: "12px 14px", borderRadius: 18, background: "rgba(255,255,255,.12)", border: "1px solid rgba(255,255,255,.2)", fontSize: 13.5, lineHeight: 1.55, color: "rgba(255,255,255,.95)" }}><b>Así funcionará</b><br />Te cuenta qué pasó, tú apruebas la cotización y él agenda la visita.</div>
      {aviso}
    </div>,
    <div key={2} style={{ padding: "0 16px 18px" }}>
      <p style={{ margin: 0, fontSize: 15, lineHeight: 1.45, color: "rgba(255,255,255,.92)" }}>Sabrás cuánto vale cada equipo hoy, comparado con anuncios parecidos, y lo publicas con todo su historial listo para enseñar.</p>
      {aviso}
    </div>,
  ];
  return (
    <section id="camino" className="ng-dark" style={{ position: "relative", padding: "60px 20px 56px", background: "linear-gradient(172deg,#0E2638 0%,#183B56 58%,#1F4D70 100%)", color: "#fff", overflow: "hidden" }}>
      <Blob color="rgba(115,153,181,.55)" style={{ top: -140, left: -140, width: 420, height: 420 }} />
      <Blob color="rgba(193,139,88,.5)" style={{ bottom: -160, right: -150, width: 480, height: 480 }} />
      <h2 style={{ ...H2, fontSize: 36, lineHeight: 1.06, letterSpacing: "-1.2px" }}>Empieza hoy.<br />Lo demás se suma.</h2>
      <p style={{ position: "relative", margin: "14px 0 0", fontSize: 16.5, lineHeight: 1.5, color: "rgba(255,255,255,.86)", maxWidth: "34ch" }}>Cada equipo que registras hoy ya trabaja para ti. Lo que sigue se construye sobre ese historial.</p>
      <div style={{ position: "relative", marginTop: 32 }}>
        {pasos.map((p, k) => (
          <div key={p.titulo} style={{ position: "relative", display: "flex", gap: 14, paddingBottom: k < 2 ? 18 : 0 }}>
            {p.line === "solid" && <div aria-hidden="true" style={{ position: "absolute", left: 21, top: 46, bottom: -2, width: 3, borderRadius: 2, background: "linear-gradient(180deg,#E3B98C,rgba(255,255,255,.25))" }} />}
            {p.line === "dashed" && <div aria-hidden="true" style={{ position: "absolute", left: 22, top: 46, bottom: -2, width: 0, borderLeft: "3px dashed rgba(255,255,255,.28)" }} />}
            <span aria-hidden="true" style={{ flex: "none", width: 46, height: 46, borderRadius: "50%", display: "flex", alignItems: "center", justifyContent: "center", color: "#fff", transition: "all .3s ease", ...nd(k) }}>{p.icon}</span>
            <div style={{ flex: 1, minWidth: 0, borderRadius: 26, overflow: "hidden", transition: "background .3s ease", ...cd(k) }}>
              <button aria-expanded={open === k} onClick={() => setOpen(k)} style={{ width: "100%", minHeight: 64, padding: "14px 16px", background: "none", border: 0, color: "inherit", textAlign: "left", display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10, cursor: "pointer" }}>
                <span style={{ fontSize: 19, fontWeight: 800, lineHeight: 1.2 }}>{p.titulo}</span>
                <span style={{ flex: "none", height: 28, padding: "0 11px", borderRadius: 14, display: "flex", alignItems: "center", fontSize: 12.5, fontWeight: 800, ...p.chipS }}>{p.chip}</span>
              </button>
              {open === k && cuerpo[k]}
            </div>
          </div>
        ))}
      </div>
      <div style={{ position: "relative", marginTop: 30, paddingTop: 22, borderTop: "1px solid rgba(255,255,255,.2)", fontSize: 21, lineHeight: 1.25, fontWeight: 800, letterSpacing: "-.4px" }}>Lo que registras hoy es lo que vale mañana.</div>
      <p style={{ position: "relative", margin: "8px 0 0", fontSize: 15, lineHeight: 1.5, color: "rgba(255,255,255,.82)", maxWidth: "36ch" }}>Mientras antes empiezas, más historial tendrás el día que quieras vender.</p>
    </section>
  );
}

function Comprador() {
  const [vote, setVote] = useState("");
  return (
    <section id="comprador" style={{ position: "relative", padding: "8px 20px 56px" }}>
      <Blob color="rgba(193,139,88,.4)" style={{ top: 120, right: -170, width: 420, height: 420 }} />
      <h2 style={H2}>Ahora tú eres el comprador.</h2>
      <p style={LEAD}>Dos anuncios de la misma lavadora usada, con seis años en casa. ¿A cuál le pagarías mejor?</p>
      <div style={{ position: "relative", marginTop: 24, borderRadius: 28, padding: 18, background: "rgba(255,255,255,.35)", border: "1.5px dashed rgba(24,59,86,.3)" }}>
        <div style={{ fontSize: 17, fontWeight: 800 }}>Lavadora usada, funciona bien</div>
        <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 9, fontSize: 14.5, lineHeight: 1.4, color: "#3B5163" }}>
          <div><b style={{ color: "#102B40" }}>Factura:</b> la tenía, ya no la encuentro.</div>
          <div><b style={{ color: "#102B40" }}>Servicios:</b> creo que le cambiaron algo hace tiempo.</div>
          <div><b style={{ color: "#102B40" }}>Garantía:</b> ya debió vencer.</div>
          <div><b style={{ color: "#102B40" }}>Manual:</b> no lo tengo.</div>
        </div>
      </div>
      <div className="gs" style={{ position: "relative", marginTop: 14, borderRadius: 28, padding: 18 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
          <div style={{ fontSize: 17, fontWeight: 800 }}>Lavadora usada, con expediente</div>
          <span aria-hidden="true" style={{ flex: "none", width: 38, height: 38, borderRadius: "50%", background: "radial-gradient(circle at 35% 30%,#E3B98C,#C18B58 70%)", display: "flex", alignItems: "center", justifyContent: "center", color: "#fff" }}><Tag /></span>
        </div>
        <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 11 }}>
          {[["Compra:", "con factura, guardada."], ["Cuidados:", "limpieza de la tina cada año y una reparación de bomba, con fecha, factura y fotos."], ["Garantía:", "vencida hace cinco años, documentada."], ["Manual:", "el de su modelo, guardado."]].map(([a, b]) => (
            <div key={a} style={{ display: "flex", gap: 10, alignItems: "flex-start" }}><span style={{ color: "#183B56", marginTop: 1 }}><Check /></span><span style={{ fontSize: 14.5, lineHeight: 1.4 }}><b>{a}</b> {b}</span></div>
          ))}
        </div>
        <div style={{ marginTop: 14, paddingTop: 12, borderTop: "1px solid rgba(24,59,86,.12)", fontSize: 13.5, lineHeight: 1.4, color: "#3B5163" }}>Todo se comprueba con los documentos guardados de cada equipo.</div>
      </div>
      <div style={{ position: "relative", marginTop: 24, fontSize: 18, fontWeight: 800 }}>¿A cuál le pagarías mejor?</div>
      <div style={{ position: "relative", marginTop: 12, display: "flex", gap: 10 }}>
        <button onClick={() => setVote("a")} aria-pressed={vote === "a"} className="g" style={{ flex: 1, minHeight: 52, borderRadius: 26, fontSize: 15, fontWeight: 800, color: "#183B56", cursor: "pointer", outline: vote === "a" ? "3px solid #183B56" : undefined }}>Sin historial</button>
        <button onClick={() => setVote("b")} aria-pressed={vote === "b"} className="gd" style={{ flex: 1, minHeight: 52, borderRadius: 26, fontSize: 15, fontWeight: 800, cursor: "pointer", outline: vote === "b" ? "3px solid #C18B58" : undefined }}>Con expediente</button>
      </div>
      <div aria-live="polite" style={{ position: "relative", marginTop: 14 }}>
        {vote === "a" && <p style={{ margin: 0, fontSize: 15, lineHeight: 1.5, color: "#3B5163" }}>Con un equipo sin historial, quien compra tiene que adivinar qué le espera. Por eso suele pedir un precio bajo para cubrirse.</p>}
        {vote === "b" && <p style={{ margin: 0, fontSize: 15, lineHeight: 1.5, color: "#3B5163" }}>Quien compra paga con más confianza cuando puede comprobar lo que le cuentan. Ese es el valor que tu equipo va juntando desde el primer día.</p>}
      </div>
      <div style={{ position: "relative", marginTop: 14, fontSize: 12.5, color: "#526574" }}>Ejemplo ilustrativo. La valoración con anuncios comparables está en camino.</div>
    </section>
  );
}

function Planes() {
  const [anual, setAnual] = useState(true);
  const [qn, setQn] = useState(3);
  const sel = (on: boolean): CSSProperties => ({ background: on ? "#183B56" : "transparent", color: on ? "#fff" : "#183B56", border: `1px solid ${on ? "#183B56" : "transparent"}` });
  const precio = (n: number, c: number, grupo?: number[]) => `$${grupo ? grupo[n <= 1 ? 0 : n <= 3 ? 1 : 2] : c * (n <= 1 ? 1 : n <= 3 ? 2 : 3)}`;
  return (
    <section id="planes" style={{ position: "relative", padding: "12px 20px 56px" }}>
      <Blob color="rgba(115,153,181,.4)" style={{ top: 40, left: -170, width: 420, height: 420 }} />
      <Blob color="rgba(193,139,88,.4)" style={{ top: 1100, right: -170, width: 420, height: 420 }} />
      <h2 style={H2}>Empieza gratis. Paga cuando te sirva.</h2>
      <p style={LEAD}>Guarda hasta 3 equipos sin pagar. Si quieres más equipos, avisos por WhatsApp o que alguien se encargue de las cotizaciones, elige un plan.</p>
      <div role="group" aria-label="Cómo quieres pagar" className="g" style={{ position: "relative", marginTop: 22, borderRadius: 26, padding: 4, display: "flex" }}>
        <button aria-pressed={anual} onClick={() => setAnual(true)} style={{ flex: 1, minHeight: 46, borderRadius: 22, fontSize: 14.5, fontWeight: 800, cursor: "pointer", ...sel(anual) }}>Al año</button>
        <button aria-pressed={!anual} onClick={() => setAnual(false)} style={{ flex: 1, minHeight: 46, borderRadius: 22, fontSize: 14.5, fontWeight: 800, cursor: "pointer", ...sel(!anual) }}>Al mes</button>
      </div>
      <p aria-live="polite" style={{ position: "relative", margin: "8px 4px 0", fontSize: 13.5, lineHeight: 1.4, color: "#3B5163" }}>{anual ? "Al año pagas alrededor de un tercio menos que al mes." : "Al mes puedes cancelar cuando quieras. Al año pagas alrededor de un tercio menos."}</p>

      <div className="g" style={{ position: "relative", marginTop: 18, borderRadius: 28, padding: 18 }}>
        <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 10 }}><div style={{ fontSize: 20, fontWeight: 800 }}>Free</div><div style={{ fontSize: 26, fontWeight: 800, letterSpacing: "-.6px" }}>$0</div></div>
        <div style={{ marginTop: 2, fontSize: 14, color: "#3B5163" }}>Para ver qué tienes en casa</div>
        <Lista items={["Hasta 3 equipos en 1 dirección", "La IA lee la etiqueta del fabricante de cada equipo", "1 cotización de regalo", "Recordatorios básicos de cuidado"]} />
        <a href={REGISTRO} className="g" style={{ marginTop: 16, minHeight: 52, borderRadius: 26, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 15, fontWeight: 800, color: "#183B56" }}>Empezar gratis</a>
      </div>

      <div className="gd ng-dark" style={{ position: "relative", marginTop: 30, borderRadius: 32, padding: "26px 20px 20px" }}>
        <span style={{ position: "absolute", top: -14, left: 20, height: 28, padding: "0 13px", borderRadius: 14, background: "linear-gradient(145deg,#E3B98C,#C18B58)", color: "#3A2108", fontSize: 12.5, fontWeight: 800, display: "flex", alignItems: "center", boxShadow: "0 6px 14px rgba(24,59,86,.3)" }}>Más elegido</span>
        <div style={{ fontSize: 20, fontWeight: 800 }}>Plus</div>
        <div style={{ marginTop: 6, display: "flex", alignItems: "baseline", gap: 8 }}><span style={{ fontSize: 46, fontWeight: 800, letterSpacing: "-1.8px", lineHeight: 1 }}>{anual ? "$249" : "$32"}</span><span style={{ fontSize: 14, fontWeight: 700, opacity: .92 }}>{anual ? "al año" : "al mes"}</span></div>
        <div style={{ marginTop: 6, fontSize: 14, opacity: .92 }}>Para que no se te pase nada</div>
        <Lista color="#E3B98C" gap={11} items={["Hasta 20 equipos y varias direcciones", "Avisos por WhatsApp de qué cuidar y cuándo", "La IA lee tu garantía y te avisa antes de que venza", anual ? "6 créditos incluidos al año" : "6 créditos al año, que se suman mes a mes", "Créditos extra a $32 cada uno"]} />
        <a href={REGISTRO} style={{ marginTop: 18, minHeight: 54, borderRadius: 27, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 15.5, fontWeight: 800, background: "#F6F2EC", color: "#183B56", boxShadow: "0 10px 24px rgba(0,0,0,.25)" }}>Elegir Plus</a>
      </div>

      <div className="gs" style={{ position: "relative", marginTop: 18, borderRadius: 30, padding: 20 }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
          <div style={{ fontSize: 20, fontWeight: 800 }}>Concierge</div>
          <span aria-hidden="true" style={{ flex: "none", width: 38, height: 38, borderRadius: "50%", background: "radial-gradient(circle at 35% 30%,#E3B98C,#C18B58 70%)", display: "flex", alignItems: "center", justifyContent: "center", color: "#fff" }}><Spark size={20} /></span>
        </div>
        <div style={{ marginTop: 6, display: "flex", alignItems: "baseline", gap: 8 }}><span style={{ fontSize: 40, fontWeight: 800, letterSpacing: "-1.5px", lineHeight: 1 }}>{anual ? "$795" : "$99"}</span><span style={{ fontSize: 14, fontWeight: 700, color: "#526574" }}>{anual ? "al año" : "al mes"}</span></div>
        <div style={{ marginTop: 6, fontSize: 14, color: "#3B5163" }}>Para que alguien lo resuelva</div>
        <Lista gap={11} items={["Hasta 50 equipos y varias direcciones", "Un asistente que agenda, da seguimiento y te ayuda a reclamar la garantía", anual ? "15 créditos incluidos al año" : "15 créditos al año, que se suman mes a mes", "Historial que se puede traspasar y reporte de valor para vender", "Créditos extra a $30 cada uno"]} />
        <a href={REGISTRO} className="gd" style={{ marginTop: 18, minHeight: 54, borderRadius: 27, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 15.5, fontWeight: 800 }}>Elegir Concierge</a>
      </div>

      <div className="g" style={{ position: "relative", marginTop: 26, borderRadius: 30, padding: "20px 18px" }}>
        <h3 style={{ margin: 0, fontSize: 20, lineHeight: 1.2, fontWeight: 800, letterSpacing: "-.4px" }}>¿Cuánto cuesta pedir cotizaciones?</h3>
        <p style={{ margin: "8px 0 0", fontSize: 14.5, lineHeight: 1.45, color: "#3B5163" }}>1 crédito por 1 cotización, 2 por hasta 3 y 3 por hasta 5. Te llegan las de los primeros técnicos que responden; para comparar, elige más de una. Si ninguno cotiza, no pagas.</p>
        <div role="group" aria-label="Cuántas cotizaciones" style={{ marginTop: 14, display: "flex", gap: 8 }}>
          {[1, 3, 5].map((n) => (
            <button key={n} aria-pressed={qn === n} onClick={() => setQn(n)} style={{ flex: 1, minHeight: 46, borderRadius: 23, border: "1px solid #183B56", background: qn === n ? "#183B56" : "transparent", color: qn === n ? "#fff" : "#183B56", fontSize: 14.5, fontWeight: 800, cursor: "pointer" }}>{n === 1 ? "1 cotización" : `Hasta ${n}`}</button>
          ))}
        </div>
        <div aria-live="polite" style={{ marginTop: 10 }}>
          {[["Free", 35, [35, 69, 98]], ["Plus", 32, undefined], ["Concierge", 30, undefined]].map(([nombre, c, grupo]) => {
            const ok = true;
            return (
              <div key={nombre as string} style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12, minHeight: 56, borderTop: "1px solid rgba(24,59,86,.1)" }}>
                <div><div style={{ fontSize: 15, fontWeight: 800 }}>{nombre}</div><div style={{ fontSize: 12.5, color: "#526574" }}>{grupo ? "$35 el crédito, menos por grupo" : `$${c} cada crédito`}</div></div>
                <div style={{ fontSize: ok ? 22 : 14, fontWeight: 800, color: ok ? "#102B40" : "#5F7080", textAlign: "right" }}>{precio(qn, c as number, grupo as number[] | undefined)}</div>
              </div>
            );
          })}
        </div>
        <p style={{ margin: "10px 0 0", fontSize: 13.5, lineHeight: 1.45, color: "#3B5163" }}>Recargas desde 3 créditos, con tarjeta u OXXO. Duran 12 meses.</p>
      </div>
      <p style={{ position: "relative", margin: "18px 4px 0", fontSize: 14.5, lineHeight: 1.5, color: "#3B5163" }}><b style={{ color: "#102B40" }}>El servicio lo pagas directo al técnico.</b> NidoGuard no te cobra comisión por el trabajo, solo por conseguirte y compararte las cotizaciones.</p>
      <p style={{ position: "relative", margin: "10px 4px 0", fontSize: 12.5, lineHeight: 1.45, color: "#526574" }}>Precios en pesos mexicanos con IVA incluido.</p>
    </section>
  );
}

export default function Landing() {
  return (
    <div className="ng-landing" style={{ fontFamily: "var(--font-sans)" }}>
      <header style={{ position: "relative", zIndex: 2, display: "flex", alignItems: "center", justifyContent: "space-between", padding: "16px 20px 0" }}>
        <Logo size={38} />
      </header>
      <main>
        {/* 1. Apertura */}
        <section style={{ position: "relative", padding: "28px 20px 40px" }}>
          <Blob color="rgba(115,153,181,.75)" style={{ top: -120, left: -120, width: 460, height: 460 }} />
          <Blob color="rgba(193,139,88,.45)" style={{ top: 620, right: -150, width: 420, height: 420 }} />
          <h1 style={{ position: "relative", margin: 0, fontSize: 38, lineHeight: 1.05, fontWeight: 800, letterSpacing: "-1.3px" }}>Tu tiempo vale más que buscar técnicos.</h1>
          <p style={{ position: "relative", margin: "16px 0 0", fontSize: 17, lineHeight: 1.5, color: "#3B5163", maxWidth: "34ch" }}>Nosotros cotizamos, agendamos y cuidamos tus equipos para que duren más.</p>
          <a href={REGISTRO} className="gd" style={{ position: "relative", marginTop: 22, height: 56, borderRadius: 28, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 16, fontWeight: 800 }}>Empezar gratis</a>
          <div style={{ position: "relative", marginTop: 8, textAlign: "center", fontSize: 13, color: "#526574" }}>Hasta 3 equipos sin costo.</div>
          <a href="#planes" style={{ position: "relative", display: "flex", minHeight: 44, marginTop: 4, alignItems: "center", justifyContent: "center", fontSize: 14.5, fontWeight: 800, color: "#183B56", textDecoration: "underline", textUnderlineOffset: 4 }}>Ver planes</a>
          <div style={{ position: "relative", marginTop: 14, height: 290 }}>
            <svg aria-hidden="true" viewBox="0 0 170 220" width={170} height={220} style={{ position: "absolute", left: 90, top: 34, filter: "drop-shadow(0 18px 24px rgba(24,59,86,.25))" }}><rect x="4" y="4" width="162" height="212" rx="26" fill="#FBF8F3" stroke="#D5DEE5" strokeWidth="2" /><path d="M4 46h162" stroke="#D5DEE5" strokeWidth="2" /><circle cx="30" cy="26" r="7" fill="#7399B5" /><rect x="104" y="18" width="46" height="16" rx="8" fill="#E4EDF4" /><circle cx="85" cy="132" r="60" fill="#183B56" /><circle cx="85" cy="132" r="48" fill="#7399B5" opacity=".7" /><circle cx="85" cy="132" r="36" fill="#183B56" opacity=".45" /><path d="M58 112a34 34 0 0 1 24-16" stroke="#fff" strokeOpacity=".7" strokeWidth="5" strokeLinecap="round" fill="none" /></svg>
            <div className="g" style={{ position: "absolute", left: 0, top: 22, padding: "9px 14px", borderRadius: 20, display: "flex", alignItems: "center", gap: 8, fontSize: 13.5, fontWeight: 800 }}><svg {...svgBase} width={17} height={17} viewBox="0 0 24 24" strokeWidth={2.2}><path d="M12 3 4 6v6c0 5 3.5 8 8 9 4.5-1 8-4 8-9V6z" /><path d="m9 12 2 2 4-4" /></svg>3 cotizaciones en camino</div>
            <div className="g" style={{ position: "absolute", right: 0, top: 150, width: 158, padding: "10px 14px", borderRadius: 20, display: "flex", alignItems: "flex-start", gap: 8, fontSize: 13.5, fontWeight: 800, lineHeight: 1.3 }}><span style={{ marginTop: 1 }}><svg {...svgBase} width={17} height={17} viewBox="0 0 24 24" strokeWidth={2.2}><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></svg></span>Mantenimiento: limpiar el filtro en 3 días</div>
            <div className="g" style={{ position: "absolute", left: 0, top: 222, padding: "9px 14px", borderRadius: 20, display: "flex", alignItems: "center", gap: 8, fontSize: 13.5, fontWeight: 800 }}><svg {...svgBase} width={17} height={17} viewBox="0 0 24 24" strokeWidth={2.2}><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" /><path d="M14 3v5h5M9 13h6M9 17h6" /></svg>Cita con el fabricante</div>
          </div>
        </section>
        <Mantenimiento />
        <Historial />
        <Registro />
        <Camino />
        <Comprador />
        <Planes />
        <section style={{ position: "relative", padding: "40px 20px 120px" }}>
          <Blob color="rgba(193,139,88,.5)" style={{ bottom: -160, left: -120, width: 520, height: 520 }} />
          <Blob color="rgba(115,153,181,.5)" style={{ top: -60, right: -140, width: 360, height: 360 }} />
          <div style={{ position: "relative", fontSize: 46, lineHeight: 1.02, fontWeight: 800, letterSpacing: "-1.8px" }}>Mejor vida.<br />Más valor.</div>
          <p style={{ position: "relative", margin: "20px 0 0", fontSize: 14, lineHeight: 1.5, color: "#3B5163" }}>¿Tienes varias propiedades o un negocio? <a href={`${CONTACTO}?subject=${encodeURIComponent("Varias propiedades o negocio")}`} style={{ fontWeight: 800, color: "#183B56", textDecoration: "underline", textUnderlineOffset: 3 }}>Escríbenos</a> y lo platicamos.</p>
          <footer className="ng-footer" style={{ position: "relative", marginTop: 28, paddingTop: 16, borderTop: "1px solid rgba(24,59,86,.14)", display: "flex", flexWrap: "wrap", gap: "6px 18px", fontSize: 13, color: "#526574" }}>
            <span>© NidoGuard</span>
            <a href="/privacidad">Aviso de privacidad</a>
            <a href="/terminos">Términos y condiciones</a>
          </footer>
        </section>
      </main>
      {/* Botón fijo */}
      <div style={{ position: "sticky", bottom: 14, zIndex: 5, padding: "0 16px", marginTop: -84, height: 70, pointerEvents: "none" }}>
        <a href={REGISTRO} className="gd" style={{ pointerEvents: "auto", height: 56, borderRadius: 28, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 16, fontWeight: 800 }}>Empezar gratis</a>
      </div>
    </div>
  );
}
