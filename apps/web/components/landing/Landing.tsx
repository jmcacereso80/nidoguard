import type { CSSProperties, ReactNode } from "react";

// Pagina de inicio publica de Porfa (holaporfa.app). Igual al lienzo PorfaLanding (escritorio y movil).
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

const LOGO = "/marca/porfa-logotipo-color.svg";

// Imagenes en WebP (1x y 2x) dentro de /marca/landing. Las pantallas son de la app real con datos de ejemplo (sin ningun usuario real),
// menos "pantalla-horarios" (¿Cuál te late?), que todavia no existe en la app y viene del lienzo.
const RUTA = "/marca/landing";
type Pulpito = "pulpo-escucha" | "pulpo-llamada" | "pulpo-celebra";
type Pantalla = "pantalla-inicio" | "pantalla-pedido" | "pantalla-esperando" | "pantalla-horarios";
const srcset = (n: string, w1: number) => `${RUTA}/${n}.webp ${w1}w, ${RUTA}/${n}@2x.webp ${w1 * 2}w`;

/** El pulpito es decorativo: alt vacio. */
function PulpoImg({ n, className, sizes, lazy, prioridad, style }: { n: Pulpito; className?: string; sizes: string; lazy?: boolean; prioridad?: boolean; style?: CSSProperties }) {
  /* eslint-disable-next-line @next/next/no-img-element */
  return <img className={className} src={`${RUTA}/${n}.webp`} srcSet={srcset(n, 280)} sizes={sizes} width={560} height={576} alt="" loading={lazy ? "lazy" : undefined} fetchPriority={prioridad ? "high" : undefined} decoding="async" style={style} />;
}

/** Un telefono con una pantalla de la app. La de la portada carga primero; las demas, al llegar a ellas. */
function Telefono({ n, alt, prioridad }: { n: Pantalla; alt: string; prioridad?: boolean }) {
  return (
    <div className="pf-tel">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src={`${RUTA}/${n}.webp`} srcSet={srcset(n, 390)} sizes="(max-width: 860px) 234px, 280px" width={780} height={1688} alt={alt}
        {...(prioridad ? { fetchPriority: "high" as const } : { loading: "lazy" as const })} decoding="async" />
    </div>
  );
}

const PILLS: [ReactNode, string][] = [
  [<Svg key="a" s={18} d={IC.wa} c="#12263F" />, "Les escribe por WhatsApp"],
  [<Svg key="b" s={18} d={IC.tel} c="#12263F" />, "Les llama por ti"],
  [<Cal key="c" s={18} c="#12263F" />, "Te agenda y te recuerda"],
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

function Paso({ n, t, d, fondo, pantalla, alt, pulpo, volteado }: { n: string; t: string; d: string; fondo: string; pantalla: Pantalla; alt: string; pulpo: Pulpito; volteado?: boolean }) {
  return (
    <div className={`pf-paso${volteado ? " pf-voltea" : ""}`}>
      <div className="pf-txt">
        <div style={{ fontSize: 15, fontWeight: 700, color: "#2B4BF2" }}>{n}</div>
        <h3 style={{ marginTop: 10, fontSize: 40, letterSpacing: "-.8px" }}>{t}</h3>
        <p style={{ marginTop: 14, maxWidth: "34ch", fontSize: 19, lineHeight: 1.55, color: "#4A5B73" }}>{d}</p>
      </div>
      <div className="pf-pasopanel" style={{ background: fondo }}>
        <Telefono n={pantalla} alt={alt} />
        <PulpoImg n={pulpo} className="pf-pulpo pf-pasopulpo" sizes="(max-width: 860px) 100px, 160px" lazy />
      </div>
    </div>
  );
}

export default function Landing() {
  return (
    <div className="pf-root" style={{ fontFamily: "Manrope,Arial,sans-serif", color: "#12263F", background: "#FBFCFE" }}>
      <a className="pf-salta" href="#contenido">Saltar al contenido</a>
      <header className="pf-wrap" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 16, height: 96 }}>
        <a href="#inicio" aria-label="Porfa, inicio" style={{ display: "flex" }}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={LOGO} alt="Porfa" width={120} height={49} style={{ display: "block" }} />
        </a>
        <nav aria-label="Principal" className="pf-navlinks">
          <a className="pf-navlink" href="#como">Cómo funciona</a>
          <a className="pf-navlink" href="#encargos">Encargos</a>
          <a className="pf-navlink" href="#precios">Precios</a>
          <a className="pf-navbtn" href={APP}>Entrar</a>
        </nav>
      </header>

      <main id="contenido">
        <section id="inicio" aria-labelledby="h-inicio" className="pf-wrap" style={{ paddingTop: 24, paddingBottom: 120 }}>
          <div className="pf-hero">
            <div className="pf-txt">
              <h1 id="h-inicio" className="pf-h1big" style={{ fontSize: 80, letterSpacing: "-2.5px", whiteSpace: "nowrap" }}>Tú dile a Porfa.</h1>
              <p className="pf-lead" style={{ margin: "24px 0 0", maxWidth: "30ch", fontSize: 22, lineHeight: 1.5, color: "#4A5B73" }}>Pídeselo en la app. Porfa les escribe por WhatsApp o les llama, y te deja la cita o el servicio agendado.</p>
              <ul className="pf-chips" aria-label="Lo que hace Porfa por ti">
                {PILLS.map(([ic, t]) => <li key={t}>{ic}{t}</li>)}
              </ul>
              <div className="pf-ctas" style={{ marginTop: 34, display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center" }}>
                <a className="pf-cta" href={APP}>Prueba Porfa</a>
                <a className="pf-cta2" href="#como">Cómo funciona</a>
              </div>
            </div>
            <div className="pf-heroarte">
              <Telefono n="pantalla-inicio" alt="Pantalla de inicio de la app de Porfa: escribe lo que necesitas y ve tus pendientes" prioridad />
              <PulpoImg n="pulpo-escucha" className="pf-pulpo pf-pulpohero" sizes="(max-width: 860px) 150px, 270px" prioridad />
            </div>
          </div>
        </section>

        <section id="como" aria-labelledby="h-como" className="pf-wrap" style={{ paddingBottom: 130 }}>
          <h2 id="h-como" className="pf-h2big" style={{ fontSize: 56, letterSpacing: "-1.5px", textAlign: "center" }}>Así funciona.</h2>
          <p style={{ margin: "16px auto 0", maxWidth: "40ch", textAlign: "center", fontSize: 19, lineHeight: 1.5, color: "#4A5B73" }}>Tú lo pides en la app. Porfa se comunica con el lugar y te deja todo agendado.</p>
          <Paso n="Paso 1" t="Pídelo en la app." d="Escríbele o mándale un audio, como a un cuate. Si le falta algo, Porfa te pregunta antes de moverse." fondo="#DCE8FF"
            pantalla="pantalla-pedido" alt="La app con el pedido escrito: corte de pelo para Luna" pulpo="pulpo-escucha" />
          <Paso n="Paso 2" t="Porfa les escribe o les llama." d="Contacta de tu parte a tus lugares de confianza. Si no pueden, busca otros cerca. Tú sigues con tu día y te avisa aquí cuando contesten." fondo="#12263F" volteado
            pantalla="pantalla-esperando" alt="Inicio de la app con el pendiente esperando que el lugar conteste" pulpo="pulpo-llamada" />
          <Paso n="Paso 3" t="Tú escoges y queda agendado." d="Te enseña lo que le respondieron: horario, precio y qué incluye. Tú escoges, Porfa lo aparta y te lo recuerda." fondo="#FFE1D5"
            pantalla="pantalla-horarios" alt="La app muestra tres horarios con su precio para escoger uno" pulpo="pulpo-celebra" />
        </section>

        <section id="encargos" aria-labelledby="h-encargos" className="pf-wrap" style={{ paddingBottom: 130 }}>
          <h2 id="h-encargos" className="pf-h2big" style={{ fontSize: 56, letterSpacing: "-1.5px", textAlign: "center" }}>¿Qué le puedes encargar?</h2>
          <p style={{ margin: "16px auto 0", maxWidth: "42ch", textAlign: "center", fontSize: 19, lineHeight: 1.5, color: "#4A5B73" }}>Ocho brazos para tus pendientes. Cuatro encargos de todos los días, para ti y para tu familia.</p>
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
            <PulpoImg n="pulpo-celebra" sizes="200px" lazy style={{ display: "block", margin: "0 auto", width: 200, height: "auto" }} />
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
