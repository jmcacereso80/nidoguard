export type Pose = "saluda" | "busca" | "llamada" | "listo";
const PROPORCION: Record<Pose, number> = { saluda: 408 / 420, busca: 411 / 420, llamada: 408 / 420, listo: 404 / 420 };

/** El pulpito de Porfa. `alto` es el alto en px; el ancho sale de la pose. Se anima solo (ver globals.css). */
export function Pulpo({ pose, alto, alt = "", className = "" }: { pose: Pose; alto: number; alt?: string; className?: string }) {
  const animacion = pose === "busca" ? "pulpo-busca" : pose === "listo" ? "pulpo-listo" : "";
  // eslint-disable-next-line @next/next/no-img-element
  return <img src={`/marca/pulpo-${pose}.webp`} alt={alt} width={Math.round(alto * PROPORCION[pose])} height={alto} className={`pulpo ${animacion} ${className}`} />;
}
