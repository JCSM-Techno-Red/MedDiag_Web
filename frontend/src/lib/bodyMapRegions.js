// -*- coding: utf-8 -*-
// Definição das regiões do Mapa Corporal Interativo.
//
// Cada região é desenhada como um polígono (ou elipse, para partes
// arredondadas como cabeça/orelhas/articulações) que compõe, junto com as
// demais, a silhueta completa do corpo — não é mais um retângulo genérico
// sobreposto a um contorno "fantasma": a própria região É o desenho do
// corpo. Isso permite um boneco proporcional (ombros mais largos que a
// cintura, quadris alargados, membros afunilados, mãos e pés com dedos
// individuais) mantendo o SVG leve (sem curvas Bézier complexas).
//
// IMPORTANTE: os "id" de cada região são os mesmos usados antes — o backend
// (mapa_corporal.py) e o laudo em PDF não precisam de nenhuma alteração.
//
// Observação de simplificação: por se tratar de um diagrama esquemático,
// "esquerdo"/"direito" seguem a orientação de quem olha para a tela (não a
// convenção clínica de lateralidade do paciente).

export const VISTA = { FRONTAL: "frontal", POSTERIOR: "posterior" };

export const ESCALA_DOR = [
  { valor: 0, label: "Sem dor" },
  { valor: 1, label: "1" },
  { valor: 2, label: "2" },
  { valor: 3, label: "3" },
  { valor: 4, label: "4" },
  { valor: 5, label: "5" },
  { valor: 6, label: "6" },
  { valor: 7, label: "7" },
  { valor: 8, label: "8" },
  { valor: 9, label: "9" },
  { valor: 10, label: "Dor insuportável" },
];

export const TIPOS_SINTOMA = [
  "Dor constante",
  "Dor intermitente",
  "Pontada",
  "Ardência",
  "Queimação",
  "Pressão",
  "Coceira",
  "Dormência",
  "Formigamento",
  "Rigidez",
  "Inchaço",
  "Sensibilidade",
  "Espasmos",
  "Cólica",
  "Outro",
];

export function corPorIntensidade(intensidade) {
  if (intensidade <= 0) return "#8C8674";
  if (intensidade <= 3) return "#3F7D58";
  if (intensidade <= 6) return "#B8862C";
  if (intensidade <= 8) return "#D9822B";
  return "#C0392B";
}

export function labelIntensidade(intensidade) {
  if (intensidade <= 0) return "Sem dor";
  if (intensidade <= 3) return "Leve";
  if (intensidade <= 6) return "Moderada";
  if (intensidade <= 8) return "Intensa";
  return "Muito intensa";
}

export const VIEWBOX = "0 0 300 640";
const EIXO = 150; // eixo vertical de simetria do boneco

// ---------------------------------------------------------------------
// Helpers de construção/espelhamento — autoro apenas o lado esquerdo (ou
// as partes centrais) e gero o lado direito automaticamente espelhando em
// torno do eixo vertical, evitando divergência de coordenadas entre lados.
// ---------------------------------------------------------------------
function poly(pontos) {
  return { tipo: "poly", pontos };
}
function elip(cx, cy, rx, ry) {
  return { tipo: "ellipse", cx, cy, rx, ry };
}
function ret(x, y, w, h, rx = 4) {
  return { tipo: "rect", x, y, w, h, rx };
}

function espelharShape(shape) {
  if (shape.tipo === "poly") {
    return poly(shape.pontos.map(([x, y]) => [2 * EIXO - x, y]));
  }
  if (shape.tipo === "ellipse") {
    return elip(2 * EIXO - shape.cx, shape.cy, shape.rx, shape.ry);
  }
  return ret(2 * EIXO - shape.x - shape.w, shape.y, shape.w, shape.h, shape.rx);
}

// Recebe a definição de uma região do lado ESQUERDO e devolve o par
// [esquerda, direita], gerando a direita por espelhamento geométrico.
function par(idBase, labelBase, shapeEsquerda) {
  return [
    { id: `${idBase}_esquerdo`, label: `${labelBase} esquerdo`, lado: "esquerdo", shape: shapeEsquerda },
    { id: `${idBase}_direito`, label: `${labelBase} direito`, lado: "direito", shape: espelharShape(shapeEsquerda) },
  ];
}
// Variante para ids que usam sufixo feminino ("...esquerda"/"...direita")
function parF(idBase, labelBase, shapeEsquerda) {
  return [
    { id: `${idBase}_esquerda`, label: `${labelBase} esquerda`, lado: "esquerdo", shape: shapeEsquerda },
    { id: `${idBase}_direita`, label: `${labelBase} direita`, lado: "direito", shape: espelharShape(shapeEsquerda) },
  ];
}
// Dedo individual (mão): ids compostos, ex. dedo_polegar_mao_esquerda
function parDedoMao(nome, labelNome, shapeEsquerda) {
  return [
    { id: `dedo_${nome}_mao_esquerda`, label: `${labelNome} (mão esquerda)`, lado: "esquerdo", shape: shapeEsquerda },
    { id: `dedo_${nome}_mao_direita`, label: `${labelNome} (mão direita)`, lado: "direito", shape: espelharShape(shapeEsquerda) },
  ];
}
// Dedo individual (pé)
function parDedoPe(idNome, labelNome, shapeEsquerda) {
  return [
    { id: `${idNome}_pe_esquerdo`, label: `${labelNome} (pé esquerdo)`, lado: "esquerdo", shape: shapeEsquerda },
    { id: `${idNome}_pe_direito`, label: `${labelNome} (pé direito)`, lado: "direito", shape: espelharShape(shapeEsquerda) },
  ];
}

// ===================================================================
// VISTA FRONTAL
// ===================================================================

// --- Cabeça e rosto (região central, sem espelhamento) ---
// O crânio é uma elipse; o maxilar é um trapézio cuja borda SUPERIOR tem
// exatamente a largura da elipse no ponto de encontro (y=70), evitando o
// efeito de "aba solta" que apareceria se o maxilar fosse mais largo que a
// cabeça nesse ponto.
const CRANIO = elip(150, 48, 28, 30);
const CABECA_FRONTAL = [
  { id: "couro_cabeludo", label: "Couro cabeludo", lado: null, shape: CRANIO },
  { id: "testa", label: "Testa", lado: null, shape: ret(126, 34, 48, 14, 6) },
  { id: "olhos", label: "Olhos", lado: null, shape: ret(128, 50, 44, 8, 4) },
  { id: "nariz", label: "Nariz", lado: null, shape: ret(143, 58, 14, 12, 5) },
  { id: "mandibula", label: "Mandíbula", lado: null, shape: poly([[131, 70], [169, 70], [163, 94], [137, 94]]) },
  { id: "boca", label: "Boca", lado: null, shape: ret(136, 73, 28, 8, 4) },
  { id: "pescoco", label: "Pescoço", lado: null, shape: poly([[137, 94], [163, 94], [168, 120], [132, 120]]) },
];

// --- Orelhas (par) ---
const OREL_ESQ = elip(121, 62, 6.5, 11);

// --- Tronco: contorno com ombros largos, cintura marcada e quadril alargado.
const CLAVICULA = poly([[132, 120], [168, 120], [204, 132], [96, 132]]);
const PEITO = poly([[96, 132], [204, 132], [232, 148], [236, 190], [64, 190], [68, 148]]);
const CORACAO = elip(140, 158, 13, 16);
const PULMAO_ESQ = ret(76, 138, 26, 46, 8);
const COSTELAS = poly([[64, 190], [236, 190], [222, 232], [78, 232]]);
const ABDOMEN_SUP = poly([[78, 232], [222, 232], [216, 264], [84, 264]]);
const ABDOMEN_INF = poly([[84, 264], [216, 264], [204, 296], [96, 296]]);
const FLANCO_ESQ = poly([[64, 192], [82, 192], [90, 262], [72, 262]]);
const PELVE = poly([[96, 296], [204, 296], [190, 330], [110, 330]]);
const QUADRIL_ESQ = elip(96, 316, 24, 22);

// --- Braço esquerdo (segmentado do ombro à mão) ---
const OMBRO_ESQ = elip(66, 138, 21, 17);
const BRACO_ESQ = poly([[68, 132], [40, 138], [34, 222], [60, 226]]);
const COTOVELO_ESQ = poly([[34, 222], [60, 226], [56, 250], [30, 246]]);
const ANTEBRACO_ESQ = poly([[30, 246], [56, 250], [58, 332], [40, 334]]);
const PUNHO_ESQ = poly([[40, 334], [58, 332], [56, 348], [42, 350]]);
const MAO_ESQ = poly([[42, 350], [56, 348], [62, 394], [34, 396]]);
const POLEGAR_ESQ = poly([[58, 368], [74, 362], [80, 380], [64, 390]]);
const MINIMO_ESQ = ret(34, 396, 5.6, 15, 3);
const ANELAR_ESQ = ret(39.8, 396, 5.6, 22, 3);
const MEDIO_ESQ = ret(45.6, 396, 5.6, 25, 3);
const INDICADOR_ESQ = ret(51.4, 396, 5.6, 21, 3);

// --- Perna esquerda ---
const COXA_ESQ = poly([[92, 326], [130, 328], [124, 448], [88, 444]]);
const JOELHO_ESQ = poly([[88, 444], [124, 448], [120, 470], [84, 466]]);
const CANELA_ESQ = poly([[84, 466], [120, 470], [110, 552], [82, 550]]);
const TORNOZELO_ESQ = poly([[82, 550], [110, 552], [106, 572], [84, 570]]);
const PE_ESQ = poly([[84, 570], [106, 572], [114, 596], [92, 610], [72, 598]]);
const HALUX_ESQ = ret(100, 604, 11, 13, 5);
const DEDO2_ESQ = ret(92, 604, 7.5, 11, 3);
const DEDO3_ESQ = ret(84, 604, 7.5, 10, 3);
const DEDO4_ESQ = ret(77, 603, 7, 9, 3);
const DEDO5_ESQ = ret(70, 601, 6.5, 8, 3);

export const REGIOES_FRONTAL = [
  ...CABECA_FRONTAL,
  { id: "orelha_esquerda", label: "Orelha esquerda", lado: "esquerdo", shape: OREL_ESQ },
  { id: "orelha_direita", label: "Orelha direita", lado: "direito", shape: espelharShape(OREL_ESQ) },

  { id: "clavicula", label: "Clavícula", lado: null, shape: CLAVICULA },
  ...par("ombro", "Ombro", OMBRO_ESQ),

  { id: "peito", label: "Peito", lado: null, shape: PEITO },
  { id: "coracao", label: "Coração", lado: null, shape: CORACAO },
  { id: "pulmao_esquerdo", label: "Pulmão esquerdo", lado: "esquerdo", shape: PULMAO_ESQ },
  { id: "pulmao_direito", label: "Pulmão direito", lado: "direito", shape: espelharShape(PULMAO_ESQ) },
  { id: "costelas", label: "Costelas", lado: null, shape: COSTELAS },

  { id: "abdomen_superior", label: "Abdômen superior", lado: null, shape: ABDOMEN_SUP },
  { id: "abdomen_inferior", label: "Abdômen inferior", lado: null, shape: ABDOMEN_INF },
  { id: "flanco_esquerdo", label: "Flanco esquerdo", lado: "esquerdo", shape: FLANCO_ESQ },
  { id: "flanco_direito", label: "Flanco direito", lado: "direito", shape: espelharShape(FLANCO_ESQ) },

  { id: "pelve", label: "Pelve", lado: null, shape: PELVE },
  { id: "quadril_esquerdo", label: "Quadril esquerdo", lado: "esquerdo", shape: QUADRIL_ESQ },
  { id: "quadril_direito", label: "Quadril direito", lado: "direito", shape: espelharShape(QUADRIL_ESQ) },

  ...par("braco", "Braço", BRACO_ESQ),
  ...par("cotovelo", "Cotovelo", COTOVELO_ESQ),
  ...par("antebraco", "Antebraço", ANTEBRACO_ESQ),
  ...par("punho", "Punho", PUNHO_ESQ),
  ...parF("mao", "Mão", MAO_ESQ),
  ...parDedoMao("polegar", "Polegar", POLEGAR_ESQ),
  ...parDedoMao("minimo", "Mínimo", MINIMO_ESQ),
  ...parDedoMao("anelar", "Anelar", ANELAR_ESQ),
  ...parDedoMao("medio", "Dedo médio", MEDIO_ESQ),
  ...parDedoMao("indicador", "Indicador", INDICADOR_ESQ),

  ...parF("coxa", "Coxa", COXA_ESQ),
  ...par("joelho", "Joelho", JOELHO_ESQ),
  ...parF("canela", "Canela", CANELA_ESQ),
  ...par("tornozelo", "Tornozelo", TORNOZELO_ESQ),
  ...par("pe", "Pé", PE_ESQ),
  ...parDedoPe("dedo_halux", "Hálux", HALUX_ESQ),
  ...parDedoPe("dedo2", "2º dedo", DEDO2_ESQ),
  ...parDedoPe("dedo3", "3º dedo", DEDO3_ESQ),
  ...parDedoPe("dedo4", "4º dedo", DEDO4_ESQ),
  ...parDedoPe("dedo5", "5º dedo", DEDO5_ESQ),
].map((r) => ({ ...r, vista: VISTA.FRONTAL }));

// ===================================================================
// VISTA POSTERIOR — reaproveita a mesma silhueta de membros (braços,
// pernas, mãos e pés têm forma equivalente vistos de frente ou de trás
// neste diagrama esquemático) e redesenha apenas o tronco/cabeça.
// ===================================================================
const COURO_CABELUDO_POST = elip(150, 46, 32, 38);
const PESCOCO_POST = poly([[132, 78], [168, 78], [170, 100], [130, 100]]);
const COLUNA_CERVICAL = poly([[140, 100], [160, 100], [162, 128], [138, 128]]);
const OMBRO_POST_ESQ = elip(66, 112, 21, 17);
const COSTAS_SUP = poly([[68, 122], [232, 122], [222, 172], [78, 172]]);
const COLUNA_TORACICA = poly([[138, 128], [162, 128], [166, 190], [134, 190]]);
const FLANCO_POST_ESQ = poly([[64, 174], [82, 174], [90, 232], [72, 232]]);
const COSTAS_MED = poly([[78, 174], [222, 174], [216, 216], [84, 216]]);
const COSTAS_INF = poly([[84, 216], [216, 216], [204, 258], [96, 258]]);
const COLUNA_LOMBAR = poly([[134, 192], [166, 192], [170, 256], [130, 256]]);
const NADEGAS = poly([[96, 260], [204, 260], [192, 316], [108, 316]]);
const QUADRIL_POST_ESQ = elip(96, 288, 24, 20);

const BRACO_POST_ESQ = poly([[68, 116], [40, 122], [34, 206], [60, 210]]);
const COTOVELO_POST_ESQ = poly([[34, 206], [60, 210], [56, 234], [30, 230]]);
const ANTEBRACO_POST_ESQ = poly([[30, 230], [56, 234], [58, 316], [40, 318]]);
const PUNHO_POST_ESQ = poly([[40, 318], [58, 316], [56, 332], [42, 334]]);
const MAO_POST_ESQ = poly([[42, 334], [56, 332], [62, 378], [34, 380]]);

const COXA_POST_ESQ = poly([[92, 314], [130, 316], [124, 436], [88, 432]]);
const JOELHO_POST_ESQ = poly([[88, 432], [124, 436], [120, 458], [84, 454]]);
const PANTURRILHA_ESQ = poly([[84, 454], [120, 458], [110, 540], [82, 538]]);
const TORNOZELO_POST_ESQ = poly([[82, 538], [110, 540], [106, 560], [84, 558]]);
const PE_POST_ESQ = poly([[84, 558], [106, 560], [112, 580], [96, 588], [78, 580]]);

export const REGIOES_POSTERIOR = [
  { id: "couro_cabeludo", label: "Couro cabeludo", lado: null, shape: COURO_CABELUDO_POST },
  { id: "pescoco", label: "Pescoço", lado: null, shape: PESCOCO_POST },
  { id: "coluna_cervical", label: "Coluna cervical", lado: null, shape: COLUNA_CERVICAL },

  ...par("ombro", "Ombro", OMBRO_POST_ESQ),
  { id: "costas_superiores", label: "Costas superiores", lado: null, shape: COSTAS_SUP },
  { id: "coluna_toracica", label: "Coluna torácica", lado: null, shape: COLUNA_TORACICA },
  { id: "flanco_esquerdo", label: "Flanco esquerdo", lado: "esquerdo", shape: FLANCO_POST_ESQ },
  { id: "flanco_direito", label: "Flanco direito", lado: "direito", shape: espelharShape(FLANCO_POST_ESQ) },
  { id: "costas_medias", label: "Costas médias", lado: null, shape: COSTAS_MED },
  { id: "costas_inferiores", label: "Costas inferiores", lado: null, shape: COSTAS_INF },
  { id: "coluna_lombar", label: "Coluna lombar", lado: null, shape: COLUNA_LOMBAR },

  { id: "nadegas", label: "Nádegas", lado: null, shape: NADEGAS },
  { id: "quadril_esquerdo", label: "Quadril esquerdo", lado: "esquerdo", shape: QUADRIL_POST_ESQ },
  { id: "quadril_direito", label: "Quadril direito", lado: "direito", shape: espelharShape(QUADRIL_POST_ESQ) },

  ...par("braco", "Braço", BRACO_POST_ESQ),
  ...par("cotovelo", "Cotovelo", COTOVELO_POST_ESQ),
  ...par("antebraco", "Antebraço", ANTEBRACO_POST_ESQ),
  ...par("punho", "Punho", PUNHO_POST_ESQ),
  ...parF("mao", "Mão", MAO_POST_ESQ),

  ...parF("coxa", "Coxa", COXA_POST_ESQ),
  { id: "joelho_esquerdo", label: "Joelho esquerdo (posterior)", lado: "esquerdo", shape: JOELHO_POST_ESQ },
  { id: "joelho_direito", label: "Joelho direito (posterior)", lado: "direito", shape: espelharShape(JOELHO_POST_ESQ) },
  ...parF("panturrilha", "Panturrilha", PANTURRILHA_ESQ),
  ...par("tornozelo", "Tornozelo", TORNOZELO_POST_ESQ),
  ...par("pe", "Pé", PE_POST_ESQ),
].map((r) => ({ ...r, vista: VISTA.POSTERIOR }));

export const REGIOES_POR_VISTA = {
  [VISTA.FRONTAL]: REGIOES_FRONTAL,
  [VISTA.POSTERIOR]: REGIOES_POSTERIOR,
};

// Centro geométrico da forma — usado para posicionar o marcador de dor.
export function centroDaForma(shape) {
  if (shape.tipo === "ellipse") return { x: shape.cx, y: shape.cy };
  if (shape.tipo === "poly") {
    const xs = shape.pontos.map((p) => p[0]);
    const ys = shape.pontos.map((p) => p[1]);
    return {
      x: xs.reduce((a, b) => a + b, 0) / xs.length,
      y: ys.reduce((a, b) => a + b, 0) / ys.length,
    };
  }
  return { x: shape.x + shape.w / 2, y: shape.y + shape.h / 2 };
}

// ---------------------------------------------------------------------
// Suavização de cantos — transforma qualquer polígono reto num "path"
// com cantos arredondados (mesma ideia do border-radius do CSS, só que
// para vértices arbitrários). Não muda nenhuma coordenada de origem —
// só a forma como ela é desenhada — então hit-test, centro do marcador
// e o backend (que usa seu próprio sistema de coordenadas para o PDF)
// continuam intocados.
function subV(a, b) {
  return [a[0] - b[0], a[1] - b[1]];
}
function addV(a, b) {
  return [a[0] + b[0], a[1] + b[1]];
}
function mulV(a, s) {
  return [a[0] * s, a[1] * s];
}
function comprimento(a) {
  return Math.hypot(a[0], a[1]) || 1;
}
function normalizar(a) {
  const l = comprimento(a);
  return [a[0] / l, a[1] / l];
}

// Raio "editorial" por tamanho da forma: painéis grandes (tronco, braço,
// coxa) recebem um arredondamento mais generoso; peças pequenas (polegar,
// mandíbula) recebem um raio contido para preservar a silhueta.
export function raioSugerido(pontos) {
  let perimetro = 0;
  for (let i = 0; i < pontos.length; i++) {
    perimetro += comprimento(subV(pontos[(i + 1) % pontos.length], pontos[i]));
  }
  const media = perimetro / pontos.length;
  return Math.max(4, Math.min(11, media * 0.22));
}

// Gera o atributo "d" com cantos arredondados. O raio de cada canto é
// limitado a 42% do comprimento da aresta mais curta que toca aquele
// vértice — assim formas pequenas nunca se autointerseccionam.
export function caminhoArredondado(pontos, raio) {
  const r = raio ?? raioSugerido(pontos);
  const n = pontos.length;
  const entrada = [];
  const saida = [];
  for (let i = 0; i < n; i++) {
    const anterior = pontos[(i - 1 + n) % n];
    const atual = pontos[i];
    const proximo = pontos[(i + 1) % n];
    const arestaEntrada = subV(atual, anterior);
    const arestaSaida = subV(proximo, atual);
    const rEntrada = Math.min(r, comprimento(arestaEntrada) * 0.42);
    const rSaida = Math.min(r, comprimento(arestaSaida) * 0.42);
    entrada.push(subV(atual, mulV(normalizar(arestaEntrada), rEntrada)));
    saida.push(addV(atual, mulV(normalizar(arestaSaida), rSaida)));
  }
  const f = (n2) => n2.toFixed(2);
  let d = `M ${f(entrada[0][0])},${f(entrada[0][1])} `;
  for (let i = 0; i < n; i++) {
    d += `L ${f(entrada[i][0])},${f(entrada[i][1])} `;
    d += `Q ${f(pontos[i][0])},${f(pontos[i][1])} ${f(saida[i][0])},${f(saida[i][1])} `;
  }
  return d + "Z";
}
