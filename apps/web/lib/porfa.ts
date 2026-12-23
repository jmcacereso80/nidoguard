// Tipos y datos de Porfa: encargos, contactos de confianza, familia y preferencias.
export type Tipo = "cita" | "servicio" | "plan" | "empresa";
export const TIPOS: { id: Tipo; nombre: string; icono: string; categoria: Categoria; titulo: string; pregunta: string; placeholder: string }[] = [
  { id: "cita", nombre: "Cita", icono: "calendar", categoria: "citas", titulo: "¿Qué cita necesitas?", pregunta: "¿Para qué?", placeholder: "Ej. limpieza dental, uñas con María…" },
  { id: "empresa", nombre: "Empresa", icono: "building", categoria: "empresas", titulo: "¿Qué hay que resolver?", pregunta: "Cuéntame qué pasó", placeholder: "Ej. me cobraron de más en el internet…" },
  { id: "servicio", nombre: "Servicio", icono: "wrench", categoria: "servicios", titulo: "¿Qué servicio necesitas?", pregunta: "¿Qué hay que hacer?", placeholder: "Ej. destapar el fregadero…" },
  { id: "plan", nombre: "Plan", icono: "star", categoria: "planes", titulo: "¿Qué plan quieres armar?", pregunta: "¿Qué quieres hacer?", placeholder: "Ej. mesa para 6 el sábado…" },
];
export type Categoria = "citas" | "servicios" | "planes" | "empresas";
export const CATEGORIAS: { id: Categoria; nombre: string }[] = [
  { id: "citas", nombre: "Citas" }, { id: "servicios", nombre: "Servicios" }, { id: "planes", nombre: "Planes" },
  { id: "empresas", nombre: "Empresas" },
];
export const tipoDe = (id: string) => TIPOS.find((t) => t.id === id) ?? TIPOS[0];

export type Contacto = { id: string; categoria: Categoria; tipo: string; nombre: string; pais: "MX" | "CO"; telefono: string; canal: "whatsapp" | "llamada"; con_quien: string | null; notas: string | null };
/** Los predefinidos de cada categoria (copia de los del servidor, para que siempre salgan aunque tarde en cargar). */
export const CATALOGO_BASE: Record<Categoria, string[]> = {
  citas: ["Dentista", "Doctor", "Salón de belleza", "Uñas", "Barbería", "Spa o masajes", "Gimnasio o clases", "Veterinario", "Estética para tu mascota", "Laboratorio de análisis"],
  servicios: ["Plomero", "Electricista", "Limpieza de casa", "Tintorería y lavandería", "Cerrajero", "Pintor", "Jardinero", "Fumigación", "Técnico de aparatos", "Fletes y mudanzas"],
  planes: ["Restaurantes", "Bares", "Cafeterías", "Salón de fiestas", "Pastelería", "Taquiza o banquete", "Cine y teatro", "Conciertos y eventos", "Hoteles", "Actividades con niños"],
  empresas: ["Internet y cable", "Celular", "Luz", "Gas", "Agua", "Banco", "Tarjetas de crédito", "Seguros", "Paquetería", "Tiendas en línea"],
};

export type Contactos = { catalogo: Record<Categoria, string[]>; contactos: Contacto[] };
export type Familiar = { id: string; clase: "persona" | "mascota"; nombre: string; detalle: string | null; raza: string | null; edad: string | null; notas: string | null };
export type Preferencias = { recordar_dia_antes: boolean; recordar_hora_antes: boolean; tope_gasto: number; forma_pedir: "paso" | "rapido" };
export type Vuelta = { n: number; de: string; resumen: string; precio: string | null; incluye: string[]; horarios: string[]; condiciones: string | null; transcripcion: string | null; no_confirmada?: boolean; at: string; siguiente: { accion: string; nota: string | null } | null; sin_respuesta?: boolean; incompleta?: boolean; opciones?: { nombre: string; telefono: string; direccion: string; calificacion: number | null; canal?: "whatsapp" | "llamada" | null; reservar_url?: string; web?: string; categoria?: string }[] };
export type ResumenListo = { tipo: Tipo; garantia: string | null; solucion: string | null; plazo: string | null; negocio: string | null; precio: string | null; anticipo: string | null; duracion: string | null; condiciones: string | null; llevar: string[]; incluye: string[]; lugar: string | null; folio: string | null; para: string | null; atiende: string | null };
export type Encargo = {
  id: string; tipo: Tipo; subtipo: string | null; titulo: string; que: string; estado: "borrador" | "preguntando" | "respuesta" | "confirmando" | "listo" | "cancelado";
  modo: "contacto" | "busca" | "numero" | "yo"; para: string | null; contacto_id: string | null; destino_nombre: string | null; destino_telefono: string | null;
  cuando_texto: string | null; vueltas: Vuelta[]; resultado: { titulo?: string; lugar?: string | null; folio?: string | null; guardado?: boolean; en_linea?: string } | null;
  inicio: string | null; fin: string | null; creditos: number; canal_destino?: "whatsapp" | "llamada" | null; aviso_intento?: string | null; guardable?: boolean; negocio_dijo?: string | null; telefono_compartido?: boolean; detalles?: string | null; necesita_ok: boolean; dato_pendiente?: string | null; resumen_listo?: ResumenListo | null; creado: string;
};
export type Hoy = { necesita_ok: Encargo[]; en_eso: Encargo[]; agenda: Encargo[] };

export const CUANDO = ["Lo antes posible", "Hoy", "Mañana", "Esta semana", "Fin de semana"];

export const hora = (iso: string) => new Date(iso).toLocaleTimeString("es-MX", { hour: "numeric", minute: "2-digit", hour12: true }).replace(/\s?([ap])\.?\s?m\.?/i, " $1m");
export const primeraMayus = (t: string) => t.charAt(0).toUpperCase() + t.slice(1);   // "martes, 22 de diciembre" -> "Martes, 22 de diciembre" (con "capitalize" salía "De")
export const diaLargo = (iso: string) => primeraMayus(new Date(iso).toLocaleDateString("es-MX", { weekday: "long", day: "numeric", month: "long" }));

/** Adivina de qué tipo es lo que la persona escribió, por palabras clave (sin IA todavía). Si dudamos, es una cita; el paso siguiente deja corregirlo. */
const PALABRAS: [Tipo, RegExp][] = [
  ["cita", /\b(cita|dentista|doctor|doctora|medico|consulta|veterinari|vet\b|unas|barber|peluquer|corte de pelo|masaje|spa\b|estetica|gimnasio|clase|laboratorio|analisis)/],
  ["empresa", /\b(cobro|cobraron|cobran|factura|recibo|reembolso|devolucion|reclam|queja|aclarar|internet|cable|celular|telcel|izzi|totalplay|cfe|luz\b|gas\b|agua\b|banco|tarjeta|seguro|paqueteria|pedido|contrato|cancelar mi)/],
  ["servicio", /\b(plomer|electricist|cerrajer|pintor|jardiner|fumigaci|limpieza|destapar|fuga|reparar|arreglar|instalar|flete|mudanza|tecnico|tintoreria|lavanderia|cotizar|cotizacion)/],
  ["plan", /\b(mesa|restaurante|reserva|cena\b|cenar|cenamos|desayun|almorz|comer\b|comida|fiesta|cumple|pastel|cine\b|concierto|hotel|bar\b|taquiza|evento|plan\b)/],
];
export type Clasificacion = { tipo: Tipo | null; subtipo: string | null };
export function adivinarTipo(texto: string): Tipo {
  const t = texto.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  return PALABRAS.find(([, re]) => re.test(t))?.[0] ?? "cita";
}

/** "hace 5 min", "hace 3 h", "hace 2 días": para que la persona sepa que tan fresca es una respuesta. */
export function haceTxt(iso: string, ahora = Date.now()): string {
  const min = Math.max(0, Math.round((ahora - new Date(iso).getTime()) / 60000));
  if (min < 2) return "hace un momento";
  if (min < 60) return `hace ${min} min`;
  const h = Math.round(min / 60);
  return h < 24 ? `hace ${h} h` : `hace ${Math.round(h / 24)} ${Math.round(h / 24) === 1 ? "día" : "días"}`;
}

export const RESPUESTA_VIEJA_MIN = 180;  // pasadas 3 horas se avisa que la disponibilidad pudo cambiar
