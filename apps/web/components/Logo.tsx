/** Logo oficial de Porfa: la palabra "porfa" con una sonrisa dentro de la "o". Fuente: MARCA_PORFA/logo/svg.
 *  `size` es el alto en px. `tone="dark"` es para fondos Tinta o Azul. `solo` muestra nada mas la "o" (icono). */
export function Logo({ size = 30, tone = "light", solo = false }: { size?: number; tone?: "light" | "dark"; solo?: boolean }) {
  const tinta = tone === "dark" ? "#F5F7FC" : "#12263F";
  const o = tone === "dark" ? "#F5F7FC" : "#2B4BF2";
  const sonrisa = tone === "dark" ? "#2B4BF2" : "#FFA683";
  if (solo) {
    return (
      <svg width={size} height={size} viewBox="230 10 220 220" role="img" aria-label="Porfa" style={{ flex: "none", display: "block" }}>
        <circle cx="340" cy="120" r="100" fill={o} />
        <path fill="none" stroke={sonrisa} strokeWidth="27" strokeLinecap="round" d="M290 112C300 170 380 170 390 112" />
      </svg>
    );
  }
  return (
    <svg height={size} width={size * (948 / 385)} viewBox="0 -75 948 385" role="img" aria-label="Porfa" style={{ flex: "none", display: "block" }}>
      <circle cx="340" cy="120" r="100" fill={o} />
      <path fill="none" stroke={sonrisa} strokeWidth="27" strokeLinecap="round" d="M290 112C300 170 380 170 390 112" />
      <path fill={tinta} d="M126.4 220Q101.6 220 83.3 208.8Q65.1 197.5 55 175.4Q45 153.3 45 120Q45 89 55.2 66.7Q65.5 44.4 83.9 32.2Q102.3 20 126.7 20Q152.7 20 172.3 33Q191.9 46 202.9 68.4Q214 90.9 214 120Q214 149.1 202.7 171.7Q191.5 194.4 171.5 207.2Q151.6 220 126.4 220ZM18.6 288.6V25H65.1L81.4 77H77.9V159.1H81.4V288.6ZM114.3 159.5Q129.5 159.5 139.7 148.5Q150 137.4 150 120Q150 102.9 139.7 91.5Q129.5 80.1 114.3 80.1Q99.2 80.1 88.8 91.5Q78.3 102.9 78.3 120Q78.3 137.4 88.8 148.5Q99.2 159.5 114.3 159.5Z" />
      <path fill={tinta} d="M514.2 25 530.4 78.1V215H467.7V25ZM515.7 115 505.6 110.7V61.1L509.5 56.8Q514.2 49.8 523.3 41.3Q532.4 32.8 544.2 26.4Q556 20 568.8 20Q575 20 580.1 21Q585.1 21.9 587.8 23.9V81.2H575Q551 81.2 536.1 89.2Q521.1 97.1 515.7 115ZM625.8 215V15.3Q625.8 -6.4 634.1 -22.1Q642.5 -37.8 657.8 -46.5Q673.1 -55.2 693.6 -55.2Q704.5 -55.2 712.8 -53.8Q721.1 -52.5 725.8 -51.7V5.3Q722.7 4.5 718.6 3.5Q714.6 2.6 708.4 2.6Q698.3 2.6 693.6 8.2Q689 13.8 689 25.8V215ZM721.5 90.9H601.4V33.2H721.5ZM804.9 220Q784.7 220 769.2 212.1Q753.7 204.1 745 189.6Q736.3 175 736.3 156.4Q736.3 136.3 745.8 122.1Q755.3 108 771 100.4Q786.7 92.9 805.6 92.9Q833.9 92.9 851.8 105.9Q869.6 118.8 875 144L849.4 138.2V95.2Q849.4 85.5 842.5 78.5Q835.5 71.6 820.8 71.6Q810.3 71.6 796.7 74.3Q783.2 77 768 84.3L750.2 39.8Q767.3 31.2 787.8 25.6Q808.4 20 830.4 20Q857.2 20 875.6 29.7Q894 39.4 903.3 57Q912.6 74.7 912.6 98.7V215H859.9L847.9 177.4L875 168.8Q869.2 192.5 852 206.2Q834.7 220 804.9 220ZM826.2 177.4Q837 177.4 843.6 171.6Q850.2 165.7 850.2 156.4Q850.2 147.5 843.6 141.7Q837 135.9 826.2 135.9Q814.6 135.9 808.2 141.7Q801.8 147.5 801.8 156.4Q801.8 165.7 808.2 171.6Q814.6 177.4 826.2 177.4Z" />
    </svg>
  );
}
