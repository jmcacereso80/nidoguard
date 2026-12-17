import type { CSSProperties, ReactNode } from "react";

// Pagina de inicio publica de Porfa (holaporfa.app). Replica el lienzo PorfaLanding (escritorio y movil).
// La app vive en app.holaporfa.app.
const APP = "https://app.holaporfa.app";
const CONTACTO = "mailto:hola@holaporfa.app";

const IC = {
  tel: "M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2",
  llave: "M14.5 6.5a4 4 0 0 1 5-1l-2.6 2.6 1.5 1.5L21 7a4 4 0 0 1-5.6 5L8 19.4a2 2 0 0 1-3-3L12.4 9a4 4 0 0 1 2.1-2.5",
  cal: "M3 10h18M8 3v4M16 3v4",
  copa: "M8 3h8l-.5 6a3.5 3.5 0 0 1-7 0L8 3zM12 12.5V21M9 21h6",
  wa: "M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12z",
  ok: "m5 12 5 5 9-10",
  diente: "M12 6c-2-2-7-2-7 3 0 4 2 5 2.5 9 .3 2.5 2.5 2.5 3-.5.3-2 .7-3.5 1.5-3.5s1.2 1.5 1.5 3.5c.5 3 2.7 3 3 .5C17 14 19 13 19 9c0-5-5-5-7-3z",
  mic: "M5 11a7 7 0 0 0 14 0M12 18v3",
  gente: "M3 20a6 6 0 0 1 12 0M16 5a3.5 3.5 0 0 1 0 6.5M18 14.5a6 6 0 0 1 3 5.5",
  der: "m9 6 6 6-6 6",
  flecha: "M5 12h14M13 6l6 6-6 6",
};

function Svg({ s, d, w = 2, c = "currentColor", children, st }: { s: number; d?: string; w?: number; c?: string; children?: ReactNode; st?: CSSProperties }) {
  return (
    <svg aria-hidden="true" width={s} height={s} viewBox="0 0 24 24" fill="none" stroke={c} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round" style={st}>
      {d && <path d={d} />}
      {children}
    </svg>
  );
}
const Cal = ({ s, c }: { s: number; c?: string }) => (<Svg s={s} c={c}><rect x="3" y="5" width="18" height="16" rx="3" /><path d={IC.cal} /></Svg>);
const Mic = ({ s }: { s: number }) => (<Svg s={s}><rect x="9" y="3" width="6" height="11" rx="3" /><path d={IC.mic} /></Svg>);
const Gente = ({ s }: { s: number }) => (<Svg s={s}><circle cx="9" cy="8" r="3.5" /><path d={IC.gente} /></Svg>);

const IMG = { logo: "/marca/porfa-logotipo-color.svg", llamada: "/marca/porfa-gesto-en-llamada.svg", listo: "/marca/porfa-gesto-listo.svg", escucha: "/marca/porfa-gesto-escucha.svg" };

const PILLS: [ReactNode, string][] = [
  [<Svg key="a" s={18} d={IC.wa} c="#12263F" />, "Les escribe por WhatsApp"],
  [<Svg key="b" s={18} d={IC.tel} c="#12263F" />, "Les llama por ti"],
  [<Cal key="c" s={18} c="#12263F" />, "Te agenda y te recuerda"],
];

const DOLORES: { bg: string; ic: ReactNode; t: string; d: string }[] = [
  { bg: "#DCE8FF", ic: <Svg s={24} d={IC.tel} c="#12263F" />, t: "Reclamos con empresas", d: "Porfa explica tu problema a la empresa y se encarga de resolverlo por ti." },
  { bg: "#FFE1D5", ic: <Svg s={24} d={IC.llave} c="#12263F" />, t: "Servicios en casa", d: "Agenda a tu técnico de confianza, o consulta a varios y te los compara." },
  { bg: "#E8E9FF", ic: <Cal s={24} c="#12263F" />, t: "Citas", d: "Hace tus citas del doctor, dentista, uñas o veterinario, y te las recuerda." },
  { bg: "#DCE8FF", ic: <Svg s={24} d={IC.copa} c="#12263F" />, t: "Planes y eventos", d: "Reserva restaurantes y lugares para tus salidas y confirma con el negocio." },
];

const ENCARGOS: { bg: string; ic: ReactNode; t: string; sub: string; dolor: string; se: string }[] = [
  { bg: "#DCE8FF", ic: <Svg s={26} d={IC.tel} c="#12263F" />, t: "Resolver problemas con empresas", sub: "Cancelaciones, reclamos, cobros indebidos, garantías, devoluciones y reembolsos.", dolor: "Esperar en la línea, que te den vueltas y no saber qué decir.", se: "Explica tu problema a la empresa por WhatsApp o por llamada, le da seguimiento y se encarga de resolverlo por ti." },
  { bg: "#FFE1D5", ic: <Svg s={26} d={IC.llave} c="#12263F" />, t: "Buscar, cotizar y contratar servicios", sub: "Plomero, electricista, limpieza, mudanza.", dolor: "Llamar a varios, comparar precios y no saber en quién confiar.", se: "Agenda a tu técnico de confianza o consulta a varios, te compara horario, precio y qué incluye, y agenda el que tú escojas." },
  { bg: "#E8E9FF", ic: <Cal s={26} c="#12263F" />, t: "Citas personales y familiares", sub: "Dentista, doctor, uñas, veterinario.", dolor: "Llamar en horario de oficina, esperar respuesta y acordarte de la cita.", se: "Pide la cita al lugar por ti, la agenda y te la recuerda." },
  { bg: "#DCE8FF", ic: <Svg s={26} d={IC.copa} c="#12263F" />, t: "Planes, eventos y reservaciones", sub: "Restaurantes, cumpleaños, salidas.", dolor: "Coordinar lugar, fecha y confirmar con el negocio.", se: "Escribe o llama al lugar, confirma fecha y horario y te deja la reservación agendada." },
];

const PLANES: { n: string; precio: string; sub: string; citas: string; lis: ReactNode[]; ficha?: boolean }[] = [
  { n: "Gratis", precio: "$0", sub: "Para empezar", citas: "3 citas incluidas*", lis: ["1 crédito de regalo", <>Después, cada cita cuesta <b>$12</b>*, sin límite</>, <>Crédito: <b>$40</b></>] },
  { n: "Básico", precio: "$99 al año", sub: "o $13 al mes", citas: "16 citas incluidas*", lis: ["5 créditos incluidos", <>Después, cada cita cuesta <b>$10</b>*, sin límite</>, <>Crédito extra: <b>$33</b></>] },
  { n: "Plus", precio: "$249 al año", sub: "o $32 al mes", citas: "50 citas incluidas*", ficha: true, lis: ["15 créditos incluidos", <>Después, cada cita cuesta <b>$8</b>*, sin límite</>, <>Crédito extra: <b>$27</b></>] },
];

const CREDITOS: ReactNode[] = [
  <><b>Una cita por WhatsApp*</b> cuesta 0.3 de crédito. Con 1 crédito agendas 3 citas.</>,
  <><b>Una gestión por llamada</b>, como pedir una cotización, cuesta 1 crédito.</>,
  <><b>Siempre gratis:</b> investigar, comparar, preguntar, guardar tus contactos y los recordatorios.</>,
  <>Compras créditos cuando quieras, mínimo 3. Duran 12 meses.</>,
];

const Check = () => <Svg s={18} d={IC.ok} c="#2B4BF2" w={2.6} st={{ flex: "none", marginTop: 2 }} />;
const liSt: CSSProperties = { display: "flex", gap: 10, alignItems: "flex-start", fontSize: 16, lineHeight: 1.4 };

function Etapa({ n, t, d, children, volteado, fondo, oscuro }: { n: string; t: string; d: string; children: ReactNode; volteado?: boolean; fondo: string; oscuro?: boolean }) {
  return (
    <div className={`pf-paso${volteado ? " pf-voltea" : ""}`} style={{ marginTop: n === "Paso 1" ? 72 : 96 }}>
      <div className="pf-txt">
        <div style={{ fontSize: 15, fontWeight: 700, color: "#2B4BF2" }}>{n}</div>
        <h3 style={{ marginTop: 10, fontSize: 40, letterSpacing: "-.8px" }}>{t}</h3>
        <p style={{ marginTop: 14, fontSize: 18, lineHeight: 1.55, color: "#4A5B73", maxWidth: "36ch" }}>{d}</p>
      </div>
      <div className="pf-panel" style={{ background: fondo, color: oscuro ? "#F5F7FC" : undefined }}>{children}</div>
    </div>
  );
}

function Telefono() {
  const dias: [string, string, string][] = [["L", "14", "transparent"], ["M", "15", "transparent"], ["M", "16", "#C9DCFF"], ["J", "17", "#2B4BF2"], ["V", "18", "transparent"], ["S", "19", "#2B4BF2"], ["D", "20", "transparent"]];
  const acc = (ic: ReactNode, t: string) => (
    <span key={t} style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 5, width: 64, color: "#12263F", fontSize: 12, fontWeight: 700 }}>
      <span aria-hidden="true" style={{ width: 46, height: 46, borderRadius: "50%", background: "#E7EEF6", display: "flex", alignItems: "center", justifyContent: "center" }}>{ic}</span>{t}
    </span>
  );
  return (
    <div role="img" aria-label="Pantalla de inicio de la app de Porfa: lo que necesita tu OK, lo que Porfa está haciendo y tu día" style={{ flex: "none", width: 336, height: 699, borderRadius: 52, background: "#12263F", padding: 12, boxShadow: "0 30px 60px rgba(18,38,63,.18)" }}>
      <div style={{ width: 312, height: 675, borderRadius: 40, overflow: "hidden", textAlign: "left" }}>
        <div style={{ width: 390, height: 844, transform: "scale(.8)", transformOrigin: "0 0" }}>
          <div style={{ position: "relative", width: 390, height: 844, overflow: "hidden", color: "#12263F", background: "#FBFCFE", padding: "52px 20px 26px", display: "flex", flexDirection: "column" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 8, height: 44 }}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={IMG.logo} alt="Porfa" width={92} height={37} style={{ display: "block", marginRight: "auto" }} />
              <span style={{ width: 44, height: 44, borderRadius: "50%", background: "#fff", border: "1px solid rgba(18,38,63,.08)", display: "flex", alignItems: "center", justifyContent: "center" }}><Gente s={20} /></span>
              <span style={{ width: 44, height: 44, borderRadius: "50%", background: "#E7EEF6", display: "flex", alignItems: "center", justifyContent: "center", fontWeight: 700, fontSize: 16 }}>A</span>
            </div>
            <div style={{ marginTop: 14, fontFamily: "Gabarito,Arial,sans-serif", fontWeight: 700, lineHeight: 1.1, fontSize: 40, letterSpacing: "-.8px" }}>Miércoles</div>
            <div style={{ display: "flex", gap: 2, marginTop: 10 }}>
              {dias.map(([l, n, p], i) => (
                <span key={i} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 2, padding: "7px 0", borderRadius: 14, ...(i === 2 ? { background: "#12263F", color: "#F5F7FC" } : {}) }}>
                  <span style={{ fontSize: 11, fontWeight: 600, color: i === 2 ? undefined : "#4A5B73" }}>{l}</span>
                  <span style={{ fontFamily: "Gabarito,Arial,sans-serif", fontSize: 19, fontWeight: 700, lineHeight: 1.1 }}>{n}</span>
                  <span aria-hidden="true" style={{ width: 5, height: 5, borderRadius: "50%", background: p }} />
                </span>
              ))}
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 12, marginTop: 14 }}>
              <div style={{ background: "#FFD3C2", borderRadius: 26, padding: 16 }}>
                <div style={{ fontWeight: 700, fontSize: 14, lineHeight: 1.3 }}>Necesita tu OK</div>
                <div style={{ display: "flex", alignItems: "center", gap: 12, marginTop: 10 }}>
                  <span aria-hidden="true" style={{ width: 48, height: 48, borderRadius: "50%", background: "#FDFDFF", display: "flex", alignItems: "center", justifyContent: "center", flex: "none" }}><Svg s={23} d={IC.diente} /></span>
                  <div style={{ flex: 1, minWidth: 0 }}>
                    <div style={{ fontFamily: "Gabarito,Arial,sans-serif", fontWeight: 700, lineHeight: 1.1, fontSize: 23, letterSpacing: "-.2px" }}>Cita con tu dentista</div>
                    <p style={{ margin: "3px 0 0", fontSize: 14, lineHeight: 1.35 }}>La Dra. Pérez tiene 3 horarios</p>
                  </div>
                </div>
                <span style={{ display: "flex", alignItems: "center", justifyContent: "center", height: 48, borderRadius: 999, background: "#2B4BF2", color: "#F5F7FC", fontSize: 16, fontWeight: 700, width: "100%", marginTop: 14 }}>Escoger horario</span>
              </div>
              <span style={{ display: "block", background: "#E6EEFF", borderRadius: 20, padding: "12px 16px" }}>
                <span style={{ display: "flex", alignItems: "center", gap: 12 }}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={IMG.llamada} alt="" width={36} height={36} style={{ flex: "none" }} />
                  <span style={{ flex: 1, minWidth: 0 }}>
                    <span style={{ display: "block", fontSize: 13, color: "#3D4E66" }}>Porfa está en esto</span>
                    <span style={{ display: "block", fontSize: 16, fontWeight: 700, lineHeight: 1.3 }}>Mesa para 6 el sábado</span>
                  </span>
                  <span style={{ color: "#4A5B73", display: "flex" }}><Svg s={18} d={IC.der} w={2.2} /></span>
                </span>
                <span style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 9 }}>
                  <span aria-hidden="true" style={{ flex: 1, display: "flex", gap: 4 }}>
                    {[0, 1, 2, 3, 4].map((i) => <span key={i} style={{ flex: 1, height: 6, borderRadius: 3, background: i < 3 ? "#2B4BF2" : "#BFCFF5" }} />)}
                  </span>
                  <span style={{ fontSize: 13, color: "#3D4E66" }}>Llamada 3 de 5</span>
                </span>
              </span>
              <div style={{ padding: "4px 4px 0" }}>
                <div style={{ fontFamily: "Gabarito,Arial,sans-serif", fontWeight: 700, lineHeight: 1.1, fontSize: 20 }}>Tu día</div>
                <div style={{ display: "flex", alignItems: "stretch", gap: 14, marginTop: 8 }}>
                  <span style={{ width: 62, fontSize: 15, fontWeight: 700, lineHeight: 1.35, whiteSpace: "nowrap" }}>6:00 pm</span>
                  <span aria-hidden="true" style={{ width: 3, borderRadius: 2, background: "#12263F", flex: "none" }} />
                  <span style={{ flex: 1 }}>
                    <span style={{ display: "block", fontSize: 16, fontWeight: 700, lineHeight: 1.35 }}>Uñas con María</span>
                    <span style={{ display: "block", fontSize: 13, color: "#4A5B73", marginTop: 1 }}>Karla Nails</span>
                  </span>
                </div>
              </div>
            </div>
            <div style={{ marginTop: "auto" }}>
              <div style={{ display: "flex", justifyContent: "space-between" }}>
                {acc(<Cal s={22} />, "Cita")}{acc(<Svg s={22} d={IC.tel} />, "Empresa")}{acc(<Svg s={22} d={IC.llave} />, "Servicio")}{acc(<Svg s={22} d={IC.copa} />, "Plan")}
              </div>
              <div style={{ background: "#fff", border: "1px solid rgba(18,38,63,.08)", marginTop: 12, borderRadius: 999, padding: 6, display: "flex", alignItems: "center", gap: 6, boxShadow: "0 8px 24px rgba(18,38,63,.10)" }}>
                <span style={{ flex: "none", width: 48, height: 48, borderRadius: "50%", background: "#DCE8FF", display: "flex", alignItems: "center", justifyContent: "center" }}><Mic s={22} /></span>
                <span style={{ flex: 1, minWidth: 0, fontSize: 16, color: "#4A5B73", padding: "0 6px" }}>Porfa, sácame cita…</span>
                <span style={{ flex: "none", width: 48, height: 48, borderRadius: "50%", background: "#2B4BF2", color: "#F5F7FC", display: "flex", alignItems: "center", justifyContent: "center" }}><Svg s={22} d={IC.flecha} w={2.4} /></span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Landing() {
  const burbuja = (r: boolean, bg: string): CSSProperties => ({ borderRadius: r ? "16px 16px 6px 16px" : "16px 16px 16px 6px", background: bg, padding: "10px 14px", fontSize: 14, lineHeight: 1.45 });
  return (
    <div className="pf-root" style={{ fontFamily: "Manrope,Arial,sans-serif", color: "#12263F", background: "#FBFCFE" }}>
      <header className="pf-wrap" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 16, height: 96 }}>
        <a href="#inicio" aria-label="Porfa, inicio" style={{ display: "flex" }}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={IMG.logo} alt="Porfa" width={120} height={49} style={{ display: "block" }} />
        </a>
        <nav aria-label="Principal" className="pf-navlinks">
          <a className="pf-navlink" href="#como">Cómo funciona</a>
          <a className="pf-navlink" href="#encargos">Encargos</a>
          <a className="pf-navlink" href="#precios">Precios</a>
          <a className="pf-navbtn" href={APP}>Entrar</a>
        </nav>
      </header>

      <main>
        <section id="inicio" aria-labelledby="h-inicio" className="pf-wrap" style={{ paddingTop: 40, paddingBottom: 120, textAlign: "center" }}>
          <h1 id="h-inicio" className="pf-h1big" style={{ fontSize: 96, letterSpacing: "-3px" }}>Tú dile a Porfa.</h1>
          <p style={{ margin: "24px auto 0", maxWidth: "38ch", fontSize: 22, lineHeight: 1.5, color: "#4A5B73" }}>Pídeselo en la app. Porfa le escribe por WhatsApp o le llama al lugar, y te agenda la cita o el servicio.</p>
          <ul aria-label="Lo que hace Porfa por ti" style={{ listStyle: "none", margin: "22px 0 0", padding: 0, display: "flex", flexWrap: "wrap", gap: 10, justifyContent: "center" }}>
            {PILLS.map(([ic, t]) => (
              <li key={t} style={{ display: "flex", alignItems: "center", gap: 8, height: 40, padding: "0 16px", borderRadius: 999, background: "#E7EEF6", fontSize: 15, fontWeight: 700 }}>{ic}{t}</li>
            ))}
          </ul>

          <h2 style={{ marginTop: 72, fontSize: 36, letterSpacing: "-.8px" }}>Lo que Porfa te quita de encima.</h2>
          <ul className="pf-dolores" aria-label="Lo que Porfa hace por ti en cada encargo" style={{ marginTop: 28 }}>
            {DOLORES.map((d) => (
              <li key={d.t} className="pf-tarjeta" style={{ padding: 20, display: "flex", flexDirection: "column", gap: 12 }}>
                <span aria-hidden="true" style={{ width: 48, height: 48, borderRadius: "50%", background: d.bg, display: "flex", alignItems: "center", justifyContent: "center" }}>{d.ic}</span>
                <div style={{ fontSize: 17, fontWeight: 700 }}>{d.t}</div>
                <p style={{ fontSize: 15, lineHeight: 1.45, color: "#4A5B73" }}>{d.d}</p>
              </li>
            ))}
          </ul>
          <div className="pf-ctas" style={{ marginTop: 32, display: "flex", flexWrap: "wrap", gap: 8, justifyContent: "center", alignItems: "center" }}>
            <a className="pf-cta" href={APP}>Prueba Porfa</a>
            <a className="pf-cta2" href="#como">Cómo funciona</a>
          </div>

          <div className="pf-escena" style={{ marginTop: 56, paddingBottom: 56 }}>
            <div className="pf-flota" style={{ left: 48, top: 110, textAlign: "left" }}>
              <div className="pf-tarjeta" style={{ padding: 16, boxShadow: "0 12px 30px rgba(18,38,63,.08)" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <span aria-hidden="true" style={{ width: 36, height: 36, borderRadius: "50%", background: "#DCE8FF", display: "flex", alignItems: "center", justifyContent: "center", flex: "none" }}><Svg s={18} d={IC.wa} c="#12263F" /></span>
                  <div style={{ fontSize: 13, lineHeight: 1.35, color: "#4A5B73" }}>Porfa le escribió por WhatsApp a<br /><b style={{ color: "#12263F", fontSize: 15 }}>Karla Nails</b></div>
                </div>
                <div style={{ marginTop: 12, ...burbuja(false, "#E7EEF6") }}>Hola, le escribo de parte de Ana. ¿Tiene lugar el miércoles a las 6 con María?</div>
                <div style={{ marginTop: 8, marginLeft: "auto", width: "max-content", maxWidth: "85%", ...burbuja(true, "#DCE8FF") }}>Sí, a las 6 está libre</div>
              </div>
            </div>
            <div className="pf-flota" style={{ right: 48, top: 150, textAlign: "left" }}>
              <div className="pf-tarjeta" style={{ padding: 16, boxShadow: "0 12px 30px rgba(18,38,63,.08)" }}>
                <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={IMG.llamada} alt="" width={40} height={40} style={{ flex: "none" }} />
                  <div><div style={{ fontSize: 13, color: "#4A5B73" }}>Porfa le está llamando a</div><div style={{ fontSize: 16, fontWeight: 700, lineHeight: 1.3 }}>Consultorio Dra. Pérez</div></div>
                </div>
                <div style={{ display: "flex", alignItems: "center", gap: 10, marginTop: 12 }}>
                  <span aria-hidden="true" style={{ flex: 1, display: "flex", gap: 4 }}>
                    {["#2B4BF2", "#2B4BF2", "#C9DCFF"].map((c, i) => <span key={i} style={{ flex: 1, height: 6, borderRadius: 3, background: c }} />)}
                  </span>
                  <span style={{ fontSize: 13, color: "#4A5B73" }}>Pidiendo horario</span>
                </div>
              </div>
            </div>
            <div className="pf-flota" style={{ right: 96, top: 330, width: 270, textAlign: "left" }}>
              <div className="pf-tarjeta" style={{ padding: 16, display: "flex", alignItems: "center", gap: 12, boxShadow: "0 12px 30px rgba(18,38,63,.08)" }}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={IMG.listo} alt="" width={40} height={40} style={{ flex: "none" }} />
                <div><div style={{ fontSize: 13, fontWeight: 700 }}>Listo, quedó agendado</div><div style={{ fontSize: 15, lineHeight: 1.35 }}>Uñas con María, miércoles 6 pm</div></div>
              </div>
            </div>
            <Telefono />
          </div>
        </section>

        <section id="como" aria-labelledby="h-como" className="pf-wrap" style={{ paddingBottom: 130 }}>
          <h2 id="h-como" className="pf-h2big" style={{ fontSize: 56, letterSpacing: "-1.5px", textAlign: "center" }}>Así funciona.</h2>
          <p style={{ margin: "16px auto 0", maxWidth: "44ch", textAlign: "center", fontSize: 19, lineHeight: 1.5, color: "#4A5B73" }}>Tú lo pides en la app. Porfa se comunica con el lugar y te deja todo agendado.</p>

          <Etapa n="Paso 1" t="Pídelo en la app." d="Escríbele o mándale un audio, como a un cuate. Si le falta algo, Porfa te pregunta antes de moverse." fondo="#DCE8FF">
            <div style={{ width: "100%", maxWidth: 380, display: "flex", flexDirection: "column", gap: 12, background: "#FBFCFE", borderRadius: 28, padding: 18, boxShadow: "0 12px 30px rgba(18,38,63,.08)" }}>
              <div style={{ display: "flex", alignItems: "center", gap: 10, paddingBottom: 6, borderBottom: "1px solid rgba(18,38,63,.08)" }}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={IMG.logo} alt="" width={74} height={30} />
                <span style={{ marginLeft: "auto", fontSize: 13, fontWeight: 700, color: "#4A5B73" }}>En la app</span>
              </div>
              <div style={{ alignSelf: "flex-end", display: "flex", alignItems: "center", gap: 10, borderRadius: "22px 22px 6px 22px", padding: "12px 16px", background: "#2B4BF2", color: "#F5F7FC" }}>
                <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="#F5F7FC"><path d="M8 5v14l11-7z" /></svg>
                <span aria-hidden="true" style={{ display: "flex", alignItems: "center", gap: 3 }}>
                  {[10, 18, 12, 22, 14, 8, 16, 10].map((h, i) => <span key={i} style={{ width: 3, height: h, borderRadius: 2, background: "#F5F7FC" }} />)}
                </span>
                <span style={{ fontSize: 14 }}>0:07</span>
              </div>
              <div style={{ alignSelf: "flex-end", maxWidth: "85%", borderRadius: "22px 22px 6px 22px", padding: "12px 16px", background: "#2B4BF2", color: "#F5F7FC", fontSize: 16, lineHeight: 1.45 }}>Porfa, consígueme plomero para mañana en la mañana</div>
              <div style={{ alignSelf: "flex-start", maxWidth: "88%", display: "flex", gap: 10, alignItems: "flex-end" }}>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={IMG.escucha} alt="" width={34} height={34} style={{ flex: "none" }} />
                <div style={{ borderRadius: "22px 22px 22px 6px", padding: "12px 16px", background: "#E7EEF6", fontSize: 16, lineHeight: 1.45 }}>Va. ¿Es para tu casa o para la oficina?</div>
              </div>
            </div>
          </Etapa>

          <Etapa n="Paso 2" t="Porfa les escribe o les llama." d="Contacta de tu parte a tus lugares de confianza, por WhatsApp o por llamada. Si no pueden, busca otros cerca y te enseña opciones." fondo="#12263F" oscuro volteado>
            <div style={{ width: "100%", maxWidth: 380, display: "flex", flexDirection: "column", alignItems: "center", gap: 26 }}>
              <div aria-hidden="true" style={{ position: "relative", width: 168, height: 168 }}>
                <svg width="168" height="168" viewBox="0 0 168 168" style={{ position: "absolute", inset: 0 }}>
                  <circle cx="84" cy="84" r="74" fill="none" stroke="rgba(245,247,252,.14)" strokeWidth="12" />
                  <circle cx="84" cy="84" r="74" fill="none" stroke="#FFA683" strokeWidth="12" strokeLinecap="round" strokeDasharray="465" strokeDashoffset="186" transform="rotate(-90 84 84)" />
                </svg>
                {/* eslint-disable-next-line @next/next/no-img-element */}
                <img src={IMG.llamada} alt="" width={96} height={96} style={{ position: "absolute", left: 36, top: 36 }} />
              </div>
              <div style={{ width: "100%", display: "flex", flexDirection: "column", gap: 8 }}>
                {[["Tu plomero de confianza", "Por WhatsApp", "No tiene lugar", "#C9DCFF", 400], ["Opción cerca 1", "Por llamada", "Llamando…", "#FFA683", 700], ["Opción cerca 2", "Por WhatsApp", "Contestó", "#F5F7FC", 700]].map(([a, b, c, col, w]) => (
                  <div key={a as string} style={{ display: "flex", alignItems: "center", gap: 12, borderRadius: 16, background: "rgba(245,247,252,.08)", padding: "12px 16px", fontSize: 15 }}>
                    <span style={{ flex: 1, minWidth: 0 }}><span style={{ display: "block", fontWeight: 700 }}>{a}</span><span style={{ display: "block", fontSize: 13, color: "#C9DCFF" }}>{b}</span></span>
                    <span style={{ color: col as string, fontWeight: w as number, textAlign: "right" }}>{c}</span>
                  </div>
                ))}
              </div>
            </div>
          </Etapa>

          <Etapa n="Paso 3" t="Tú das el OK y queda agendado." d="Te enseña lo que le respondieron: horario, precio y qué incluye. Tú escoges, Porfa lo agenda y te lo recuerda." fondo="#FFE1D5">
            <div className="pf-tarjeta" style={{ width: "100%", maxWidth: 380, padding: 22 }}>
              <div style={{ fontSize: 14, fontWeight: 700, color: "#4A5B73" }}>Te respondieron</div>
              <div style={{ marginTop: 8, fontFamily: "Gabarito,Arial,sans-serif", fontSize: 28, fontWeight: 700, lineHeight: 1.1 }}>Plomero a domicilio</div>
              <div style={{ marginTop: 14, display: "flex", flexDirection: "column", gap: 8, fontSize: 15 }}>
                {[["Cuándo", "Mañana, 10:00 am"], ["Dónde", "Tu casa"], ["Incluye", "Visita y revisión"]].map(([k, v]) => (
                  <div key={k} style={{ display: "flex", justifyContent: "space-between", gap: 12 }}><span style={{ color: "#4A5B73" }}>{k}</span><span style={{ fontWeight: 700 }}>{v}</span></div>
                ))}
              </div>
              <div style={{ marginTop: 16, display: "flex", justifyContent: "space-between", alignItems: "center", borderRadius: 14, background: "#12263F", color: "#F5F7FC", padding: "14px 16px" }}><span style={{ fontSize: 15 }}>Precio que te dieron</span><span style={{ fontSize: 20, fontWeight: 700 }}>$300</span></div>
              <p style={{ marginTop: 8, fontSize: 13, color: "#4A5B73" }}>Le pagas directo al plomero.</p>
              <div style={{ marginTop: 12, display: "flex", alignItems: "center", justifyContent: "center", height: 52, borderRadius: 999, background: "#2B4BF2", color: "#F5F7FC", fontSize: 17, fontWeight: 700 }}>Agendar</div>
            </div>
          </Etapa>
        </section>

        <section id="encargos" aria-labelledby="h-encargos" className="pf-wrap" style={{ paddingBottom: 130 }}>
          <h2 id="h-encargos" className="pf-h2big" style={{ fontSize: 56, letterSpacing: "-1.5px", textAlign: "center" }}>¿Qué le puedes encargar?</h2>
          <p style={{ margin: "16px auto 0", maxWidth: "42ch", textAlign: "center", fontSize: 19, lineHeight: 1.5, color: "#4A5B73" }}>Cuatro encargos de todos los días, para ti y para tu familia. Porfa se queda con la parte pesada.</p>
          <div className="pf-encargos" style={{ marginTop: 56 }}>
            {ENCARGOS.map((e) => (
              <div key={e.t} className="pf-tarjeta pf-enc">
                <div className="pf-cab">
                  <span aria-hidden="true" style={{ width: 56, height: 56, borderRadius: "50%", background: e.bg, display: "flex", alignItems: "center", justifyContent: "center" }}>{e.ic}</span>
                  <h3 style={{ marginTop: 16, fontSize: 28 }}>{e.t}</h3>
                  <p style={{ marginTop: 8, fontSize: 15, lineHeight: 1.45, color: "#4A5B73" }}>{e.sub}</p>
                </div>
                <div className="pf-dol"><div className="pf-etq">EL DOLOR</div><p style={{ marginTop: 8, fontSize: 18, lineHeight: 1.5 }}>{e.dolor}</p></div>
                <div><div className="pf-etq" style={{ color: "#2B4BF2" }}>PORFA SE ENCARGA</div><p style={{ marginTop: 8, fontSize: 18, lineHeight: 1.5 }}>{e.se}</p></div>
              </div>
            ))}
          </div>
        </section>

        <section id="precios" aria-labelledby="h-precios" className="pf-wrap" style={{ paddingBottom: 120 }}>
          <h2 id="h-precios" className="pf-h2big" style={{ fontSize: 56, letterSpacing: "-1.5px", textAlign: "center" }}>Precios</h2>
          <p style={{ margin: "16px auto 0", maxWidth: "44ch", textAlign: "center", fontSize: 19, lineHeight: 1.5, color: "#4A5B73" }}>Pagas solo cuando Porfa te agenda algo o te llama. Todo lo demás es gratis. Ningún plan tiene límite de citas: si se acaban las incluidas, sigues pagando solo lo que uses.</p>
          <div className="pf-precios" style={{ marginTop: 48 }}>
            {PLANES.map((p) => (
              <div key={p.n} className="pf-tarjeta" style={{ padding: 32, display: "flex", flexDirection: "column", ...(p.ficha ? { border: "2px solid #2B4BF2" } : {}) }}>
                <div style={{ fontSize: 16, fontWeight: 700, color: p.ficha ? "#2B4BF2" : "#4A5B73" }}>{p.n}</div>
                <div style={{ marginTop: 12, fontFamily: "Gabarito,Arial,sans-serif", fontSize: 48, fontWeight: 700, lineHeight: 1.1 }}>{p.precio}</div>
                <div style={{ marginTop: 6, fontSize: 15, color: "#4A5B73", minHeight: 22 }}>{p.sub}</div>
                <div style={{ marginTop: 20, borderRadius: 16, background: "#DCE8FF", padding: "14px 16px", fontFamily: "Gabarito,Arial,sans-serif", fontSize: 26, fontWeight: 700, lineHeight: 1.1 }}>{p.citas}</div>
                <ul style={{ listStyle: "none", margin: "20px 0 0", padding: 0, display: "flex", flexDirection: "column", gap: 12 }}>
                  {p.lis.map((l, i) => <li key={i} style={liSt}><Check /><span>{l}</span></li>)}
                </ul>
              </div>
            ))}
          </div>
          <div style={{ margin: "28px auto 0", maxWidth: 760, borderRadius: 20, background: "#fff", border: "1px solid rgba(18,38,63,.08)", padding: "22px 26px" }}>
            <div style={{ fontFamily: "Gabarito,Arial,sans-serif", fontSize: 22, fontWeight: 700 }}>Cómo se cuentan los créditos</div>
            <ul style={{ listStyle: "none", margin: "14px 0 0", padding: 0, display: "flex", flexDirection: "column", gap: 10 }}>
              {CREDITOS.map((l, i) => <li key={i} style={liSt}><Check /><span>{l}</span></li>)}
            </ul>
          </div>
          <p style={{ margin: "20px auto 0", maxWidth: 760, textAlign: "center", fontSize: 14, lineHeight: 1.5, color: "#4A5B73" }}>*Cita que Porfa agenda por WhatsApp. Precios en pesos mexicanos con IVA incluido.</p>

          <div className="pf-cierre pf-oscuro" style={{ marginTop: 96, borderRadius: 40, background: "#12263F", color: "#F5F7FC", padding: "80px 40px", textAlign: "center" }}>
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={IMG.listo} alt="" width={96} height={96} style={{ display: "block", margin: "0 auto" }} />
            <h2 className="pf-h2big" style={{ marginTop: 26, fontSize: 64, letterSpacing: "-2px" }}>Tú dile a Porfa.</h2>
            <p style={{ margin: "16px auto 0", maxWidth: "34ch", fontSize: 19, lineHeight: 1.5, color: "#C9DCFF" }}>Tú lo pides en la app. Porfa les escribe o les llama y te lo agenda.</p>
            <div style={{ marginTop: 34 }}><a className="pf-cta" href={APP}>Prueba Porfa</a></div>
          </div>
        </section>
      </main>

      <footer className="pf-wrap" style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: 16, paddingTop: 28, paddingBottom: 40, borderTop: "1px solid rgba(18,38,63,.1)", fontSize: 15, color: "#4A5B73" }}>
        <span>© 2026 PORFA APP. Todos los derechos reservados. México y Colombia.</span>
        <span style={{ display: "flex", gap: 20, flexWrap: "wrap" }}>
          <a href="/privacidad" style={{ color: "#4A5B73", display: "inline-flex", alignItems: "center", minHeight: 44 }}>Aviso de privacidad</a>
          <a href="/terminos" style={{ color: "#4A5B73", display: "inline-flex", alignItems: "center", minHeight: 44 }}>Términos y condiciones</a>
          <a href={CONTACTO} style={{ color: "#4A5B73", display: "inline-flex", alignItems: "center", minHeight: 44 }}>Contacto</a>
        </span>
      </footer>
      <div className="pf-barra"><a className="pf-cta" href={APP}>Prueba Porfa</a></div>
    </div>
  );
}
