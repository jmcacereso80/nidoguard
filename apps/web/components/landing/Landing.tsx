import Link from "next/link";
import { Logo } from "@/components/Logo";

// Pagina de inicio publica de Porfa (holaporfa.app). Solo se anuncia lo que ya funciona (MARCA_PORFA/MARCA.md, seccion 2).
// La app sigue en app.nidoguard.com mientras no se cambie el dominio de Clerk.
const APP = "https://app.nidoguard.com";
const CONTACTO = "mailto:hola@nidoguard.com";

const Flecha = () => (
  <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M5 12h14M13 6l6 6-6 6" /></svg>
);

const PASOS = [
  { n: "Paso 1", t: "Pídelo en la app.", d: "Dile qué necesitas y para cuándo. Si le falta algo, Porfa te pregunta antes de moverse." },
  { n: "Paso 2", t: "Porfa les escribe o les llama.", d: "Contacta de tu parte a tus lugares de confianza, por WhatsApp o por llamada. Si no pueden, busca otros cerca." },
  { n: "Paso 3", t: "Tú das el OK y queda agendado.", d: "Te enseña horario, precio y qué incluye. Tú escoges, Porfa lo agenda y te lo recuerda. Nada se paga sin tu OK." },
];

const ENCARGOS: { t: string; d: string; listo: boolean; color: string }[] = [
  { t: "Servicios en casa", d: "Plomero, electricista, técnico de tu aire o tu lavadora. Porfa consulta a varios, te compara horario y precio, y agenda el que tú escojas.", listo: true, color: "#DCE8FF" },
  { t: "Citas", d: "Doctor, dentista, uñas, veterinario. Porfa pide la cita al lugar por ti y te la recuerda.", listo: false, color: "#FFE1D5" },
  { t: "Compras", d: "Porfa compara. Tú escoges.", listo: false, color: "#E8E9FF" },
  { t: "Planes", d: "Tú pon la fecha. Porfa busca la mesa y confirma con el negocio.", listo: false, color: "#E7EEF6" },
];

export default function Landing() {
  return (
    <div className="ng-landing">
      <header className="pf-wrap" style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 16, height: 84 }}>
        <Link href="/" aria-label="Porfa, inicio" style={{ display: "flex" }}><Logo size={40} /></Link>
        <nav aria-label="Principal" style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <a className="pf-navlink" href="#como">Cómo funciona</a>
          <a className="pf-navbtn" href={APP}>Entrar</a>
        </nav>
      </header>

      <main>
        <section aria-labelledby="h-inicio" className="pf-wrap" style={{ paddingTop: 40, paddingBottom: 72, textAlign: "center" }}>
          <h1 id="h-inicio" className="pf-h1">Tú dile a Porfa.</h1>
          <p style={{ margin: "22px auto 0", maxWidth: "36ch", fontSize: 20, lineHeight: 1.5, color: "#4A5B73" }}>
            Pídele un servicio en la app. Porfa le escribe por WhatsApp o le llama al lugar, y te lo agenda. Nada se paga sin tu OK.
          </p>
          <ul aria-label="Lo que hace Porfa por ti" style={{ listStyle: "none", margin: "22px 0 0", padding: 0, display: "flex", flexWrap: "wrap", gap: 10, justifyContent: "center" }}>
            {["Les escribe por WhatsApp", "Les llama por ti", "Te agenda y te recuerda"].map((x) => (
              <li key={x} className="pf-pill">{x}</li>
            ))}
          </ul>
          <div className="pf-ctas">
            <a className="pf-cta" href={APP}>Prueba Porfa <Flecha /></a>
            <a className="pf-cta2" href="#como">Cómo funciona</a>
          </div>
        </section>

        <section id="como" aria-labelledby="h-como" className="pf-wrap" style={{ paddingBottom: 72 }}>
          <h2 id="h-como" className="pf-h2">Así funciona.</h2>
          <p className="pf-sub">Tú lo pides en la app. Porfa se comunica con el lugar y te deja todo agendado.</p>
          <ol className="pf-pasos">
            {PASOS.map((p) => (
              <li key={p.n} className="pf-card" style={{ padding: 24 }}>
                <div className="pf-etq">{p.n}</div>
                <h3 style={{ marginTop: 8, fontSize: 28, letterSpacing: "-.5px" }}>{p.t}</h3>
                <p style={{ marginTop: 10, fontSize: 16, lineHeight: 1.5, color: "#4A5B73" }}>{p.d}</p>
              </li>
            ))}
          </ol>
        </section>

        <section id="encargos" aria-labelledby="h-encargos" className="pf-wrap" style={{ paddingBottom: 72 }}>
          <h2 id="h-encargos" className="pf-h2">¿Qué le puedes encargar?</h2>
          <p className="pf-sub">Hoy Porfa ya te consigue servicios en casa. Los demás encargos llegan pronto.</p>
          <ul className="pf-encargos">
            {ENCARGOS.map((e) => (
              <li key={e.t} className="pf-card" style={{ padding: 22, display: "flex", flexDirection: "column", gap: 10 }}>
                <span aria-hidden="true" style={{ width: 44, height: 44, borderRadius: "50%", background: e.color }} />
                <h3 style={{ fontSize: 22 }}>{e.t}</h3>
                <p style={{ fontSize: 15, lineHeight: 1.45, color: "#4A5B73" }}>{e.d}</p>
                {!e.listo && <span className="pf-etq" style={{ marginTop: "auto" }}>Pronto</span>}
              </li>
            ))}
          </ul>
        </section>

        <section className="pf-wrap" style={{ paddingBottom: 72 }}>
          <div className="pf-cierre">
            <h2 className="pf-h2" style={{ color: "#F5F7FC" }}>Tú dile a Porfa.</h2>
            <p style={{ margin: "14px auto 0", maxWidth: "34ch", fontSize: 18, lineHeight: 1.5, color: "#C9DCFF" }}>Tú lo pides. Porfa se encarga. Nada se paga sin tu OK.</p>
            <a className="pf-cta pf-cta-durazno" href={APP} style={{ marginTop: 28 }}>Prueba Porfa <Flecha /></a>
          </div>
        </section>
      </main>

      <footer className="pf-wrap pf-footer">
        <span>© 2026 PORFA APP. Todos los derechos reservados. México y Colombia.</span>
        <span style={{ display: "flex", gap: 18, flexWrap: "wrap" }}>
          <Link href="/privacidad">Aviso de privacidad</Link>
          <Link href="/terminos">Términos y condiciones</Link>
          <a href={CONTACTO}>Contacto</a>
        </span>
      </footer>
    </div>
  );
}
