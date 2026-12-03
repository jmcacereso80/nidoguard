// Imagenes de arranque de iPhone (public/splash/*.jpg, generadas con scripts/generar_splash_ios.py).
// iOS muestra esta imagen en lugar de la pantalla blanca mientras abre la app instalada.
// Se escogen por medida de pantalla; cada una trae las medidas en pixeles fisicos en el nombre.
const MEDIDAS: [number, number, number][] = [
  [390, 844, 3], [393, 852, 3], [428, 926, 3], [430, 932, 3], [402, 874, 3], [440, 956, 3],
  [375, 812, 3], [414, 896, 2], [414, 896, 3], [375, 667, 2],
];

export function imagenesDeArranque() {
  return MEDIDAS.map(([w, h, d]) => ({
    url: `/splash/inicio-${w * d}x${h * d}.jpg`,
    media: `(device-width: ${w}px) and (device-height: ${h}px) and (-webkit-device-pixel-ratio: ${d}) and (orientation: portrait)`,
  }));
}
