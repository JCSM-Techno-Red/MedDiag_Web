# -*- coding: utf-8 -*-
"""
Mapa Corporal — integração com o motor de diagnóstico e com o laudo em PDF.

Este módulo é o elo entre as regiões clicadas pelo paciente no boneco
anatômico (frontend) e o motor de IA (engine.py), que só entende sintomas em
texto livre (strings) presentes no catálogo Sintomas.json.

Estratégia:
  - Cada região do corpo é associada a um pequeno conjunto de sintomas REAIS
    do catálogo (nomes exatamente iguais aos usados em Sintomas.json), para
    que a seleção no mapa realmente influencie a pontuação de compatibilidade
    calculada pela engine — não apenas fique registrada como metadado.
  - Regiões só contribuem com sintomas quando a intensidade da dor for > 0
    (intensidade 0 = "sem dor", usada quando o paciente quer registrar outro
    tipo de sintoma sem dor associada).
  - O "tipo" de sintoma escolhido no painel (queimação, formigamento, etc.)
    também é convertido em um sintoma do catálogo quando existe um
    correspondente direto.
"""
from typing import Dict, List, Optional

# Região -> lista de sintomas do catálogo (Sintomas.json) associados a ela.
# Curado a partir dos sintomas reais existentes na base para maximizar a
# precisão do diagnóstico (ver README da funcionalidade).
REGIAO_SINTOMAS: Dict[str, List[str]] = {
    "couro_cabeludo": ["dor de cabeça"],
    "testa": ["dor de cabeça frontal", "dor de cabeça"],
    "olhos": ["dor ocular", "dor atrás dos olhos", "dor retro-orbital"],
    "nariz": ["dor facial", "congestão nasal"],
    "orelha_esquerda": ["dor de ouvido"],
    "orelha_direita": ["dor de ouvido"],
    "boca": ["dor facial", "dor de dente"],
    "mandibula": ["dor facial"],
    "pescoco": ["dor cervical", "rigidez de nuca", "ínguas dolorosas no pescoço"],

    "clavicula": ["dor no ombro"],
    "ombro_esquerdo": ["dor no ombro", "síndrome do manguito rotador"],
    "ombro_direito": ["dor no ombro", "síndrome do manguito rotador"],

    "peito": ["dor no peito", "dor no peito em aperto", "dor torácica"],
    "coracao": ["dor precordial", "dor retroesternal", "dor no peito que irradia para o braço"],
    "pulmao_esquerdo": ["dor ao respirar", "dor torácica que piora com a respiração"],
    "pulmao_direito": ["dor ao respirar", "dor torácica que piora com a respiração"],
    "costelas": ["dor torácica", "dor torácica que piora com a tosse"],

    "abdomen_superior": ["dor abdominal superior", "dor no estômago"],
    "abdomen_inferior": ["dor abdominal inferior", "dor suprapúbica"],
    "flanco_esquerdo": ["dor abdominal", "dor abdominal difusa"],
    "flanco_direito": ["dor abdominal", "dor no hipocôndrio direito"],

    "pelve": ["dor pélvica crônica", "dor suprapúbica"],
    "quadril_esquerdo": ["dor no quadril"],
    "quadril_direito": ["dor no quadril"],
    "nadegas": ["dor ciática", "dor irradiada para a perna"],

    "coluna_cervical": ["dor cervical", "rigidez de nuca"],
    "coluna_toracica": ["dor na coluna", "dor dorsal"],
    "coluna_lombar": ["dor lombar", "dor lombar intensa"],
    "costas_superiores": ["dor nas costas", "dor dorsal"],
    "costas_medias": ["dor nas costas", "dor na coluna"],
    "costas_inferiores": ["dor lombar", "dor nas costas que piora ao sentar"],

    "braco_esquerdo": ["dor muscular", "dor nos músculos"],
    "braco_direito": ["dor muscular", "dor nos músculos"],
    "cotovelo_esquerdo": ["dor articular", "dor nas articulações"],
    "cotovelo_direito": ["dor articular", "dor nas articulações"],
    "antebraco_esquerdo": ["dor muscular"],
    "antebraco_direito": ["dor muscular"],
    "punho_esquerdo": ["dor articular", "dor simétrica nas mãos"],
    "punho_direito": ["dor articular", "dor simétrica nas mãos"],
    "mao_esquerda": ["dor simétrica nas mãos", "dormência"],
    "mao_direita": ["dor simétrica nas mãos", "dormência"],
    "dedo_polegar_mao_esquerda": ["dormência", "formigamento"],
    "dedo_indicador_mao_esquerda": ["dormência", "formigamento"],
    "dedo_medio_mao_esquerda": ["dormência", "formigamento"],
    "dedo_anelar_mao_esquerda": ["dormência", "formigamento"],
    "dedo_minimo_mao_esquerda": ["dormência", "formigamento"],
    "dedo_polegar_mao_direita": ["dormência", "formigamento"],
    "dedo_indicador_mao_direita": ["dormência", "formigamento"],
    "dedo_medio_mao_direita": ["dormência", "formigamento"],
    "dedo_anelar_mao_direita": ["dormência", "formigamento"],
    "dedo_minimo_mao_direita": ["dormência", "formigamento"],

    "coxa_esquerda": ["dor muscular", "dor na perna ao caminhar"],
    "coxa_direita": ["dor muscular", "dor na perna ao caminhar"],
    "joelho_esquerdo": ["dor no joelho", "dor simétrica nos joelhos"],
    "joelho_direito": ["dor no joelho", "dor simétrica nos joelhos"],
    "canela_esquerda": ["dor na perna ao caminhar"],
    "canela_direita": ["dor na perna ao caminhar"],
    "panturrilha_esquerda": ["dor na perna ao caminhar", "inchaço nas pernas"],
    "panturrilha_direita": ["dor na perna ao caminhar", "inchaço nas pernas"],
    "tornozelo_esquerdo": ["inchaço nos tornozelos", "dor articular"],
    "tornozelo_direito": ["inchaço nos tornozelos", "dor articular"],
    "pe_esquerdo": ["dor na planta do pé", "dor nas solas dos pés", "dor no calcanhar"],
    "pe_direito": ["dor na planta do pé", "dor nas solas dos pés", "dor no calcanhar"],
    "dedo_halux_pe_esquerdo": ["dor no hálux", "formigamento"],
    "dedo2_pe_esquerdo": ["formigamento"],
    "dedo3_pe_esquerdo": ["formigamento"],
    "dedo4_pe_esquerdo": ["formigamento"],
    "dedo5_pe_esquerdo": ["formigamento"],
    "dedo_halux_pe_direito": ["dor no hálux", "formigamento"],
    "dedo2_pe_direito": ["formigamento"],
    "dedo3_pe_direito": ["formigamento"],
    "dedo4_pe_direito": ["formigamento"],
    "dedo5_pe_direito": ["formigamento"],
}

# Tipo de sintoma (painel de intensidade) -> sintoma correspondente no catálogo,
# quando existir uma entrada genérica equivalente.
TIPO_SINTOMA_GENERICO: Dict[str, str] = {
    "Queimação": "queimação",
    "Ardência": "queimação",
    "Coceira": "coceira",
    "Dormência": "dormência",
    "Formigamento": "formigamento",
    "Rigidez": "rigidez",
    "Inchaço": "inchaço",
    "Espasmos": "espasmo muscular",
    "Cólica": "cólica abdominal",
}


def sintomas_das_regioes(mapa_corporal: Optional[List[dict]]) -> List[str]:
    """Converte a lista de regiões marcadas pelo paciente em sintomas de
    texto livre reconhecidos pela engine de diagnóstico. Regiões com
    intensidade 0 (sem dor) não geram sintomas de dor, mas o "tipo" ainda é
    considerado quando aplicável."""
    if not mapa_corporal:
        return []

    sintomas: set = set()
    for regiao in mapa_corporal:
        regiao_id = regiao.get("regiao_id")
        intensidade = regiao.get("intensidade", 0) or 0
        tipo = regiao.get("tipo")

        if intensidade > 0:
            sintomas.update(REGIAO_SINTOMAS.get(regiao_id, []))

        if tipo and tipo in TIPO_SINTOMA_GENERICO:
            sintomas.add(TIPO_SINTOMA_GENERICO[tipo])

    return sorted(sintomas)


# ----------------------------------------------------------------------
# Coordenadas simplificadas para desenhar o boneco anatômico no laudo PDF.
# Um único conjunto de coordenadas "canônicas" por região-base (sem sufixo de
# lado), espelhado automaticamente para esquerda/direita.
# Sistema de coordenadas: 0-120 (x) por 0-230 (y), origem no canto superior
# esquerdo de cada silhueta desenhada no PDF.
# ----------------------------------------------------------------------
_COORD_CANONICA_FRONTAL = {
    # Cabeça / pescoço — cabeça: ellipse(60,10,13,13); pescoço: rect(52,18,16,10)
    "couro_cabeludo": (60, 3), "testa": (60, 8), "olhos": (60, 13), "nariz": (60, 17),
    "orelha": (48, 12), "boca": (60, 21), "mandibula": (60, 22), "pescoco": (60, 23),
    # Tronco — hexágono ombro(26)/cintura(58)/quadril(74): [(38,26),(82,26),(90,36),(80,58),(86,74),(34,74),(40,58),(30,36)]
    "clavicula": (60, 27), "ombro": (37, 32),
    "peito": (60, 40), "coracao": (52, 42), "pulmao": (42, 40), "costelas": (60, 50),
    "abdomen_superior": (60, 58), "abdomen_inferior": (60, 66), "flanco": (41, 55),
    "pelve": (60, 72), "quadril": (37, 70), "nadegas": (60, 72),
    # Braço (polígono único ombro→punho) + mão: ellipse(14,92,7,8)
    "braco": (18, 45), "cotovelo": (15, 62), "antebraco": (16, 80), "punho": (14, 88),
    "mao": (14, 94),
    "dedo_polegar_mao": (20, 96), "dedo_indicador_mao": (17, 98), "dedo_medio_mao": (14, 99),
    "dedo_anelar_mao": (11, 98), "dedo_minimo_mao": (9, 96),
    # Perna: [(38,74),(60,74),(56,140),(40,140)] + pé: rect(36,138,20,9)
    "coxa": (48, 95), "joelho": (47, 118), "canela": (47, 130), "panturrilha": (47, 130),
    "tornozelo": (47, 139), "pe": (46, 143),
    "dedo_halux_pe": (42, 146), "dedo2_pe": (45, 146), "dedo3_pe": (48, 146),
    "dedo4_pe": (51, 146), "dedo5_pe": (54, 146),
    # Coluna / costas (vista posterior — mesma silhueta, marcadores centrados)
    "coluna_cervical": (60, 28), "coluna_toracica": (60, 45), "coluna_lombar": (60, 65),
    "costas_superiores": (60, 38), "costas_medias": (60, 52), "costas_inferiores": (60, 64),
}


def coordenada_pdf(regiao_id: str) -> Optional[tuple]:
    """Retorna (x, y) aproximados para desenhar o marcador de uma região no
    diagrama simplificado do laudo PDF, espelhando o lado quando aplicável."""
    base = regiao_id
    lado = None
    if regiao_id.endswith("_esquerda") or regiao_id.endswith("_esquerdo"):
        lado = "esquerdo"
        base = regiao_id.rsplit("_", 1)[0]
    elif regiao_id.endswith("_direita") or regiao_id.endswith("_direito"):
        lado = "direito"
        base = regiao_id.rsplit("_", 1)[0]

    ponto = _COORD_CANONICA_FRONTAL.get(base)
    if not ponto:
        return None

    x, y = ponto
    if lado == "direito":
        x = 120 - x
    return (x, y)
