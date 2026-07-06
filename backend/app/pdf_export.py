# -*- coding: utf-8 -*-
"""Geração de PDFs: laudo de diagnóstico e ficha do paciente.
Usa reportlab (Platypus) para montar documentos formatados, preservando o
mesmo conteúdo do exportador original da versão desktop (export.py), agora
em formato PDF em vez de texto puro."""
import io
from datetime import datetime
from typing import List, Dict, Optional

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.graphics.shapes import Drawing, Rect, Circle, Ellipse, String, Polygon

from app.mapa_corporal import coordenada_pdf

# Paleta alinhada à identidade visual do site (petróleo/terracota)
COR_PETROLEO = colors.HexColor("#16415C")
COR_TERRACOTA = colors.HexColor("#B5562F")
COR_TEXTO = colors.HexColor("#0F172A")
COR_TEXTO_SUAVE = colors.HexColor("#5B5648")
COR_LINHA = colors.HexColor("#DDD7C9")
COR_FUNDO_TABELA = colors.HexColor("#F8F6F1")

_styles = getSampleStyleSheet()

ESTILO_TITULO = ParagraphStyle(
    "TituloMedDiag", parent=_styles["Title"], fontName="Helvetica-Bold",
    fontSize=18, textColor=COR_PETROLEO, alignment=TA_LEFT, spaceAfter=2,
)
ESTILO_SUBTITULO = ParagraphStyle(
    "SubtituloMedDiag", parent=_styles["Normal"], fontName="Helvetica",
    fontSize=9.5, textColor=COR_TEXTO_SUAVE, spaceAfter=14,
)
ESTILO_SECAO = ParagraphStyle(
    "SecaoMedDiag", parent=_styles["Heading2"], fontName="Helvetica-Bold",
    fontSize=12.5, textColor=COR_PETROLEO, spaceBefore=16, spaceAfter=8,
)
ESTILO_CORPO = ParagraphStyle(
    "CorpoMedDiag", parent=_styles["Normal"], fontName="Helvetica",
    fontSize=10, textColor=COR_TEXTO, leading=14.5,
)
ESTILO_RODAPE = ParagraphStyle(
    "RodapeMedDiag", parent=_styles["Normal"], fontName="Helvetica-Oblique",
    fontSize=8, textColor=COR_TEXTO_SUAVE, alignment=TA_CENTER,
)
ESTILO_DESTAQUE_DOENCA = ParagraphStyle(
    "DestaqueDoenca", parent=_styles["Normal"], fontName="Helvetica-Bold",
    fontSize=13, textColor=COR_TEXTO,
)


def _cor_por_intensidade(intensidade: int) -> colors.Color:
    """Mesma escala de cores usada no mapa corporal do frontend (BodyMap.jsx),
    para que o laudo em PDF seja visualmente consistente com a tela."""
    if intensidade <= 0:
        return colors.HexColor("#8C8674")
    if intensidade <= 3:
        return colors.HexColor("#3F7D58")
    if intensidade <= 6:
        return colors.HexColor("#B8862C")
    if intensidade <= 8:
        return colors.HexColor("#D9822B")
    return colors.HexColor("#C0392B")


def _desenhar_silhueta(desenho: Drawing, origem_x: float, origem_y: float, escala: float):
    """Desenha uma silhueta humana simplificada (não realista), com
    proporções coerentes com o Mapa Corporal interativo do sistema (ombros
    mais largos que a cintura, quadris alargados, membros afunilados) —
    apenas para dar contexto visual aos marcadores de dor, sem pretensão
    anatômica exata."""
    linha = colors.HexColor("#C7C0AE")
    preenchimento = colors.HexColor("#F8F6F1")

    def r(x, y, w, h, rx=4):
        desenho.add(Rect(
            origem_x + x * escala, origem_y - (y + h) * escala, w * escala, h * escala,
            rx=rx * escala, ry=rx * escala, fillColor=preenchimento, strokeColor=linha, strokeWidth=0.6,
        ))

    def e(cx, cy, rx, ry):
        desenho.add(Ellipse(
            origem_x + cx * escala, origem_y - cy * escala, rx * escala, ry * escala,
            fillColor=preenchimento, strokeColor=linha, strokeWidth=0.6,
        ))

    def p(pontos):
        flat = []
        for x, y in pontos:
            flat.extend([origem_x + x * escala, origem_y - y * escala])
        desenho.add(Polygon(points=flat, fillColor=preenchimento, strokeColor=linha, strokeWidth=0.6))

    e(60, 10, 13, 13)                  # cabeça
    r(52, 18, 16, 10, 5)               # pescoço
    # tronco: ombros (38-82) mais largos que a cintura (58-62), quadril alarga de novo
    p([(38, 26), (82, 26), (90, 36), (80, 58), (86, 74), (34, 74), (40, 58), (30, 36)])
    p([(30, 28), (12, 32), (6, 88), (22, 90)])                 # braço esquerdo (afunilado)
    p([(90, 28), (108, 32), (114, 88), (98, 90)])              # braço direito (afunilado)
    e(14, 92, 7, 8)                    # mão esquerda
    e(106, 92, 7, 8)                   # mão direita
    p([(38, 74), (60, 74), (56, 140), (40, 140)])              # perna esquerda (afunilada)
    p([(62, 74), (84, 74), (82, 140), (66, 140)])              # perna direita (afunilada)
    r(36, 138, 20, 9, 5)               # pé esquerdo
    r(64, 138, 20, 9, 5)               # pé direito


def _desenhar_mapa_corporal(regioes: List[Dict]) -> Optional[Drawing]:
    """Gera dinamicamente (a partir das regiões marcadas) o diagrama do mapa
    corporal exibido no laudo, com um marcador colorido por região conforme a
    intensidade da dor informada. Não é uma imagem fixa — é redesenhada a
    cada geração de PDF a partir dos dados salvos no histórico."""
    if not regioes:
        return None

    largura, altura = 480, 190
    desenho = Drawing(largura, altura)
    escala = 1.35

    vistas_presentes = sorted({r.get("vista", "frontal") for r in regioes})
    origem_y = altura - 10
    origens_x = {}
    if len(vistas_presentes) == 1:
        origens_x[vistas_presentes[0]] = largura / 2 - 60 * escala
    else:
        origens_x["frontal"] = largura / 4 - 60 * escala
        origens_x["posterior"] = 3 * largura / 4 - 60 * escala

    for vista in vistas_presentes:
        ox = origens_x.get(vista, largura / 2 - 60 * escala)
        _desenhar_silhueta(desenho, ox, origem_y, escala)
        rotulo = "Frente" if vista == "frontal" else "Costas"
        desenho.add(String(ox + 60 * escala, origem_y - 176 * escala, rotulo,
                            fontSize=8, fillColor=colors.HexColor("#5B5648"), textAnchor="middle"))

    for regiao in regioes:
        vista = regiao.get("vista", "frontal")
        ox = origens_x.get(vista)
        if ox is None:
            continue
        ponto = coordenada_pdf(regiao.get("regiao_id", ""))
        if not ponto:
            continue
        x, y = ponto
        cor = _cor_por_intensidade(regiao.get("intensidade", 0))
        desenho.add(Circle(ox + x * escala, origem_y - y * escala, 4.2, fillColor=cor, strokeColor=colors.white, strokeWidth=0.8))

    # Legenda de cores
    legenda = [
        ("Leve", "#3F7D58"), ("Moderada", "#B8862C"), ("Intensa", "#D9822B"), ("Muito intensa", "#C0392B"),
    ]
    lx = 10
    ly = 8
    for texto, cor_hex in legenda:
        desenho.add(Circle(lx, ly, 3.5, fillColor=colors.HexColor(cor_hex), strokeColor=None))
        desenho.add(String(lx + 8, ly - 3, texto, fontSize=7.5, fillColor=colors.HexColor("#5B5648")))
        lx += 18 + len(texto) * 3.6

    return desenho


def gerar_png_mapa_corporal(mapa_corporal: List[Dict]) -> bytes:
    """Renderiza o mesmo diagrama do mapa corporal usado no laudo como um
    arquivo PNG independente, para o 'Histórico Visual' (download avulso da
    imagem de um atendimento). Gerado dinamicamente a partir dos dados
    salvos — reabrir o PNG mostra exatamente as mesmas marcações feitas
    pelo paciente naquele atendimento.

    Levanta RuntimeError se o backend de renderização (rlPyCairo/libcairo2)
    não estiver disponível no ambiente — ver requirements.txt.
    """
    from reportlab.graphics import renderPM  # import tardio: só é exigido por esta função

    desenho = _desenhar_mapa_corporal(mapa_corporal)
    if desenho is None:
        raise ValueError("Nenhuma região marcada no mapa corporal.")
    try:
        return renderPM.drawToString(desenho, fmt="PNG", dpi=200)
    except Exception as exc:  # pragma: no cover - depende de lib de sistema
        raise RuntimeError(
            "Renderização de PNG indisponível: instale a biblioteca de sistema "
            "libcairo2 (Debian/Ubuntu: `apt install libcairo2`) no servidor do backend."
        ) from exc


def _cabecalho(elementos, titulo: str, subtitulo: str):
    elementos.append(Paragraph("MedDiag", ESTILO_TITULO))
    elementos.append(Paragraph(titulo, ESTILO_SUBTITULO))
    elementos.append(Paragraph(subtitulo, ESTILO_SUBTITULO))
    elementos.append(HRFlowable(width="100%", color=COR_LINHA, thickness=1, spaceAfter=4))


def _rodape_disclaimer(elementos):
    elementos.append(Spacer(1, 18))
    elementos.append(HRFlowable(width="100%", color=COR_LINHA, thickness=0.6, spaceAfter=6))
    elementos.append(Paragraph(
        "Documento gerado automaticamente pelo MedDiag, ferramenta de apoio à decisão clínica. "
        "Não substitui avaliação médica profissional.",
        ESTILO_RODAPE,
    ))


def gerar_pdf_diagnostico(
    paciente_nome: str,
    sintomas: List[str],
    resultados: List[Dict],
    data_hora: Optional[datetime] = None,
    mapa_corporal: Optional[List[Dict]] = None,
) -> bytes:
    """Gera o PDF do laudo de um diagnóstico (sintomas + resultados)."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=2 * cm, bottomMargin=2 * cm, leftMargin=2 * cm, rightMargin=2 * cm,
    )
    data_hora = data_hora or datetime.now()
    elementos = []

    _cabecalho(
        elementos,
        "Relatório de Diagnóstico por Sintomas",
        f"Paciente: {paciente_nome}  •  Gerado em {data_hora.strftime('%d/%m/%Y às %H:%M')}",
    )

    elementos.append(Paragraph("Sintomas avaliados", ESTILO_SECAO))
    elementos.append(Paragraph(
        f"{len(sintomas)} sintoma(s) selecionado(s): " + ", ".join(sintomas),
        ESTILO_CORPO,
    ))

    if mapa_corporal:
        elementos.append(Paragraph("Mapa corporal", ESTILO_SECAO))

        desenho = _desenhar_mapa_corporal(mapa_corporal)
        if desenho:
            elementos.append(desenho)
            elementos.append(Spacer(1, 6))

        dados_mapa = [["Região", "Vista", "Intensidade", "Tipo", "Horário"]]
        for r in sorted(mapa_corporal, key=lambda x: x.get("intensidade", 0), reverse=True):
            horario = r.get("horario") or ""
            if isinstance(horario, str) and "T" in horario:
                try:
                    horario = datetime.fromisoformat(horario.replace("Z", "+00:00")).strftime("%d/%m/%Y %H:%M")
                except ValueError:
                    pass
            dados_mapa.append([
                r.get("regiao_label", "—"),
                "Frente" if r.get("vista") == "frontal" else "Costas",
                f"{r.get('intensidade', 0)}/10",
                r.get("tipo") or "—",
                horario or "—",
            ])

        tabela_mapa = Table(dados_mapa, colWidths=[5 * cm, 2 * cm, 2.3 * cm, 3.5 * cm, 3.7 * cm])
        tabela_mapa.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), COR_PETROLEO),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COR_FUNDO_TABELA]),
            ("GRID", (0, 0), (-1, -1), 0.5, COR_LINHA),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ]))
        elementos.append(tabela_mapa)

        observacoes = [r for r in mapa_corporal if r.get("observacao")]
        if observacoes:
            elementos.append(Spacer(1, 6))
            for r in observacoes:
                elementos.append(Paragraph(
                    f"<b>{r.get('regiao_label')}:</b> {r.get('observacao')}", ESTILO_CORPO,
                ))

    elementos.append(Paragraph("Resultados da avaliação", ESTILO_SECAO))

    if not resultados:
        elementos.append(Paragraph(
            "Nenhuma doença na base atingiu o limite mínimo de compatibilidade "
            "com os sintomas selecionados.", ESTILO_CORPO,
        ))
    else:
        dados_tabela = [["Doença", "Compatibilidade", "Severidade", "Tipo"]]
        for r in resultados[:15]:
            dados_tabela.append([
                r["doenca"], f"{r['porcentagem']:.1f}%",
                r["severidade"].capitalize(), r["tipo"].capitalize(),
            ])

        tabela = Table(dados_tabela, colWidths=[7.5 * cm, 3.5 * cm, 3.2 * cm, 2.8 * cm])
        tabela.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), COR_PETROLEO),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COR_FUNDO_TABELA]),
            ("GRID", (0, 0), (-1, -1), 0.5, COR_LINHA),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ]))
        elementos.append(tabela)

        top = resultados[0]
        elementos.append(Paragraph("Diagnóstico de maior compatibilidade", ESTILO_SECAO))
        elementos.append(Paragraph(
            f"{top['doenca']} — {top['porcentagem']:.1f}% de compatibilidade",
            ESTILO_DESTAQUE_DOENCA,
        ))
        elementos.append(Spacer(1, 6))
        elementos.append(Paragraph(f"<b>Descrição:</b> {top['descricao']}", ESTILO_CORPO))
        elementos.append(Spacer(1, 4))
        elementos.append(Paragraph(f"<b>Tratamento sugerido:</b> {top['tratamento']}", ESTILO_CORPO))
        elementos.append(Spacer(1, 4))
        elementos.append(Paragraph(
            f"<b>Sintomas correspondentes:</b> {', '.join(top['sintomas_correspondentes'])}",
            ESTILO_CORPO,
        ))

    _rodape_disclaimer(elementos)
    doc.build(elementos)
    return buffer.getvalue()


def gerar_pdf_ficha_paciente(paciente, historico: Optional[List[Dict]] = None) -> bytes:
    """Gera o PDF da ficha completa de um paciente, incluindo seu histórico
    recente de diagnósticos, se fornecido."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4,
        topMargin=2 * cm, bottomMargin=2 * cm, leftMargin=2 * cm, rightMargin=2 * cm,
    )
    elementos = []

    idade_txt = f"{paciente.idade} anos" if getattr(paciente, "idade", None) else ""
    subtitulo = " • ".join(filter(None, [paciente.sexo, idade_txt]))

    _cabecalho(
        elementos,
        f"Ficha do Paciente — {paciente.nome}",
        subtitulo or f"Gerado em {datetime.now().strftime('%d/%m/%Y às %H:%M')}",
    )

    def secao_tabela(titulo: str, campos: List[tuple]):
        elementos.append(Paragraph(titulo, ESTILO_SECAO))
        linhas = [[rotulo, valor or "—"] for rotulo, valor in campos]
        tabela = Table(linhas, colWidths=[5 * cm, 11.5 * cm])
        tabela.setStyle(TableStyle([
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("TEXTCOLOR", (0, 0), (0, -1), COR_TEXTO_SUAVE),
            ("TEXTCOLOR", (1, 0), (1, -1), COR_TEXTO),
            ("GRID", (0, 0), (-1, -1), 0.4, COR_LINHA),
            ("BACKGROUND", (0, 0), (0, -1), COR_FUNDO_TABELA),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ]))
        elementos.append(tabela)

    secao_tabela("Dados pessoais", [
        ("CPF", paciente.cpf), ("RG", paciente.rg),
        ("Nascimento", paciente.data_nascimento), ("Estado civil", paciente.estado_civil),
        ("Tipo sanguíneo", paciente.tipo_sanguineo),
    ])

    secao_tabela("Contato", [
        ("Telefone", paciente.telefone), ("Celular", paciente.celular), ("E-mail", paciente.email),
    ])

    endereco = ", ".join(filter(None, [
        paciente.endereco, paciente.numero, paciente.bairro,
        f"{paciente.cidade}/{paciente.estado}" if paciente.cidade else paciente.cidade,
    ])) or None
    secao_tabela("Endereço", [
        ("CEP", paciente.cep), ("Endereço", endereco), ("País", paciente.pais),
    ])

    secao_tabela("Contato de emergência", [
        ("Nome", paciente.contato_emergencia_nome),
        ("Telefone", paciente.contato_emergencia_telefone),
        ("Parentesco", paciente.contato_emergencia_parentesco),
    ])

    if paciente.observacoes:
        elementos.append(Paragraph("Observações", ESTILO_SECAO))
        elementos.append(Paragraph(paciente.observacoes, ESTILO_CORPO))

    if historico:
        elementos.append(Paragraph("Histórico recente de diagnósticos", ESTILO_SECAO))
        dados_hist = [["Data", "Diagnóstico principal", "Compatibilidade"]]
        for h in historico[:15]:
            data_fmt = h["data_hora"].strftime("%d/%m/%Y %H:%M") if hasattr(h["data_hora"], "strftime") else str(h["data_hora"])
            pct = f"{h['top_porcentagem']:.1f}%" if h.get("top_porcentagem") is not None else "—"
            dados_hist.append([data_fmt, h.get("top_resultado") or "—", pct])

        tabela_hist = Table(dados_hist, colWidths=[4.5 * cm, 8.5 * cm, 3.5 * cm])
        tabela_hist.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), COR_PETROLEO),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9.5),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, COR_FUNDO_TABELA]),
            ("GRID", (0, 0), (-1, -1), 0.5, COR_LINHA),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ]))
        elementos.append(tabela_hist)

    elementos.append(Spacer(1, 10))
    status_hex = "#3F7D58" if paciente.ativo else "#5B5648"
    status_txt = "Paciente ativo" if paciente.ativo else "Paciente inativo"
    elementos.append(Paragraph(
        f'<font color="{status_hex}"><b>{status_txt}</b></font>', ESTILO_CORPO,
    ))

    _rodape_disclaimer(elementos)
    doc.build(elementos)
    return buffer.getvalue()
