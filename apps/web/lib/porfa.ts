// Tipos y datos de Porfa: encargos, contactos de confianza, familia y preferencias.
export type Tipo = "cita" | "servicio" | "plan" | "compra" | "empresa";
export const TIPOS: { id: Tipo; nombre: string; icono: string; categoria: Categoria; titulo: string; pregunta: string; placeholder: string }[] = [
  { id: "cita", nombre: "Cita", icono: "calendar", categoria: "citas", titulo: "¿Qué cita necesitas?", pregunta: "¿Para qué?", placeholder: "Ej. limpieza dental, uñas con María…" },
  { id: "empresa", nombre: "Empresa", icono: "building", categoria: "empresas", titulo: "¿Qué hay que resolver?", pregunta: "Cuéntame qué pasó", placeholder: "Ej. me cobraron de más en el internet…" },
  { id: "servicio", nombre: "Servicio", icono: "wrench", categoria: "servicios", titulo: "¿Qué servicio necesitas?", pregunta: "¿Qué hay que hacer?", placeholder: "Ej. destapar el fregadero…" },
  { id: "compra", nombre: "Compra", icono: "box", categoria: "compras", titulo: "¿Qué necesitas comprar?", pregunta: "¿Qué buscas?", placeholder: "Ej. croquetas de 15 kg…" },
  { id: "plan", nombre: "Plan", icono: "star", categoria: "planes", titulo: "¿Qué plan quieres armar?", pregunta: "¿Qué quieres hacer?", placeholder: "Ej. mesa para 6 el sábado…" },
];
export type Categoria = "citas" | "servicios" | "planes" | "compras" | "empresas";
export const CATEGORIAS: { id: Categoria; nombre: string }[] = [
  { id: "citas", nombre: "Citas" }, { id: "servicios", nombre: "Servicios" }, { id: "planes", nombre: "Planes" },
  { id: "compras", nombre: "Compras" }, { id: "empresas", nombre: "Empresas" },
];
export const tipoDe = (id: string) => TIPOS.find((t) => t.id === id) ?? TIPOS[0];

export type Contacto = { id: string; categoria: Categoria; tipo: string; nombre: string; pais: "MX" | "CO"; telefono: string; canal: "whatsapp" | "llamada"; con_quien: string | null; notas: string | null };
export type Contactos = { catalogo: Record<Categoria, string[]>; contactos: Contacto[] };
export type Familiar = { id: string; clase: "persona" | "mascota"; nombre: string; detalle: string | null; raza: string | null; edad: string | null; notas: string | null };
export type Preferencias = { recordar_dia_antes: boolean; recordar_hora_antes: boolean; tope_gasto: number; forma_pedir: "paso" | "rapido" };
export type Vuelta = { n: number; de: string; resumen: string; precio: string | null; incluye: string[]; horarios: string[]; condiciones: string | null; transcripcion: string | null; at: string; siguiente: { accion: string; nota: string | null } | null; opciones?: { nombre: string; telefono: string; direccion: string; calificacion: number | null }[] };
export type Encargo = {
  id: string; tipo: Tipo; subtipo: string | null; titulo: string; que: string; estado: "borrador" | "preguntando" | "respuesta" | "confirmando" | "listo" | "cancelado";
  modo: "contacto" | "busca" | "numero" | "yo"; para: string | null; contacto_id: string | null; destino_nombre: string | null; destino_telefono: string | null;
  cuando_texto: string | null; vueltas: Vuelta[]; resultado: { titulo?: string; lugar?: string | null; folio?: string | null; guardado?: boolean } | null;
  inicio: string | null; fin: string | null; creditos: number; necesita_ok: boolean; creado: string;
};
export type Hoy = { necesita_ok: Encargo[]; en_eso: Encargo[]; agenda: Encargo[] };

export const CUANDO = ["Lo antes posible", "Hoy", "Mañana", "Esta semana", "Fin de semana"];

export const hora = (iso: string) => new Date(iso).toLocaleTimeString("es-MX", { hour: "numeric", minute: "2-digit", hour12: true }).replace(/\s?([ap])\.?\s?m\.?/i, " $1m");
export const diaLargo = (iso: string) => new Date(iso).toLocaleDateString("es-MX", { weekday: "long", day: "numeric", month: "long" });
