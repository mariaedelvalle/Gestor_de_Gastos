"""
=============================================================================
MÓDULO PDF - SISTEMA DE CONTROL DE GASTOS PERSONALES
=============================================================================
Grupo 5 | Dev 4: Del Valle
Responsabilidad: Generación de reportes PDF mensuales con gráficos y tablas

Interfaz pública (usada por Traghetti en el módulo principal):
    - generar_reporte_mensual(gastos, usuario, mes, anio, ruta_salida)
    - generar_reporte_categoria(gastos, categoria, usuario, ruta_salida)
    - exportar_listado_gastos(gastos, usuario, ruta_salida)

Dependencias:
    - reportlab  (pip install reportlab)
    - matplotlib (pip install matplotlib)
=============================================================================
"""

import os
import io
import datetime
from collections import defaultdict

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import cm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, Image as RLImage,
)

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# =============================================================================
# PALETA DE COLORES
# =============================================================================

class Paleta:
    PRIMARIO     = colors.HexColor("#2C3E50")
    SECUNDARIO   = colors.HexColor("#2980B9")
    ACENTO       = colors.HexColor("#27AE60")
    PELIGRO      = colors.HexColor("#E74C3C")
    ADVERTENCIA  = colors.HexColor("#F39C12")
    FILA_PAR     = colors.HexColor("#EBF5FB")
    FILA_IMPAR   = colors.white
    BORDE        = colors.HexColor("#AED6F1")
    GRIS_TEXTO   = colors.HexColor("#5D6D7E")
    FONDO_HEADER = colors.HexColor("#1A252F")


# =============================================================================
# ESTILOS
# =============================================================================

def _estilos():
    estilos = {
        "titulo_portada": ParagraphStyle(
            "titulo_portada",
            fontSize=28, leading=34,
            textColor=Paleta.PRIMARIO,
            alignment=TA_CENTER, fontName="Helvetica-Bold",
            spaceAfter=6,
        ),
        "subtitulo_portada": ParagraphStyle(
            "subtitulo_portada",
            fontSize=14, leading=18,
            textColor=Paleta.SECUNDARIO,
            alignment=TA_CENTER, fontName="Helvetica",
            spaceAfter=4,
        ),
        "seccion": ParagraphStyle(
            "seccion",
            fontSize=13, leading=16,
            textColor=Paleta.PRIMARIO,
            fontName="Helvetica-Bold",
            spaceBefore=14, spaceAfter=6,
        ),
        "normal": ParagraphStyle(
            "normal",
            fontSize=9, leading=13,
            textColor=colors.black,
            fontName="Helvetica",
        ),
        "normal_gris": ParagraphStyle(
            "normal_gris",
            fontSize=9, leading=13,
            textColor=Paleta.GRIS_TEXTO,
            fontName="Helvetica",
        ),
        "dato_grande": ParagraphStyle(
            "dato_grande",
            fontSize=22, leading=26,
            textColor=Paleta.SECUNDARIO,
            alignment=TA_CENTER, fontName="Helvetica-Bold",
        ),
        "etiqueta_kpi": ParagraphStyle(
            "etiqueta_kpi",
            fontSize=8, leading=10,
            textColor=Paleta.GRIS_TEXTO,
            alignment=TA_CENTER, fontName="Helvetica",
        ),
        "alerta": ParagraphStyle(
            "alerta",
            fontSize=9, leading=13,
            textColor=Paleta.PELIGRO,
            fontName="Helvetica-Bold",
        ),
    }
    return estilos


# =============================================================================
# HELPERS
# =============================================================================

def _fmt_dinero(valor: float) -> str:
    return f"$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _nombre_mes(numero_mes: int) -> str:
    meses = [
        "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
    ]
    return meses[numero_mes] if 1 <= numero_mes <= 12 else "?"


def _filtrar_por_mes(gastos: list, mes: int, anio: int) -> list:
    resultado = []
    for g in gastos:
        try:
            fecha = datetime.date.fromisoformat(g["fecha"])
            if fecha.month == mes and fecha.year == anio:
                resultado.append(g)
        except (KeyError, ValueError):
            pass
    return resultado


def _agrupar_por_categoria(gastos: list) -> dict:
    totales = defaultdict(float)
    for g in gastos:
        cat = g.get("categoria", "Sin categoria")
        totales[cat] += float(g.get("monto", 0))
    return dict(totales)


# =============================================================================
# GRAFICOS
# =============================================================================

def _grafico_torta(totales_categoria: dict, titulo: str = "Distribucion por categoria") -> io.BytesIO:
    categorias = list(totales_categoria.keys())
    valores    = list(totales_categoria.values())
    colores_plt = [
        "#2980B9","#27AE60","#E74C3C","#F39C12","#8E44AD",
        "#16A085","#D35400","#2C3E50","#1ABC9C","#C0392B",
    ]
    fig, ax = plt.subplots(figsize=(5.5, 4), dpi=130)
    wedges, texts, autotexts = ax.pie(
        valores, labels=None,
        autopct="%1.1f%%",
        colors=colores_plt[:len(categorias)],
        startangle=140,
        wedgeprops=dict(edgecolor="white", linewidth=1.5),
        pctdistance=0.82,
    )
    for at in autotexts:
        at.set_fontsize(8)
        at.set_color("white")
        at.set_fontweight("bold")
    ax.legend(
        wedges,
        [f"{c}  ({_fmt_dinero(v)})" for c, v in zip(categorias, valores)],
        loc="center left", bbox_to_anchor=(1.02, 0.5),
        fontsize=7.5, frameon=False,
    )
    ax.set_title(titulo, fontsize=10, fontweight="bold", color="#2C3E50", pad=10)
    fig.patch.set_facecolor("white")
    plt.tight_layout()
    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return buf


def _grafico_barras(totales_categoria: dict, titulo: str = "Gasto total por categoria") -> io.BytesIO:
    categorias = list(totales_categoria.keys())
    valores    = list(totales_categoria.values())
    pares = sorted(zip(valores, categorias), reverse=True)
    valores    = [p[0] for p in pares]
    categorias = [p[1] for p in pares]
    colores_barras = [
        "#2980B9","#27AE60","#E74C3C","#F39C12","#8E44AD",
        "#16A085","#D35400","#2C3E50","#1ABC9C","#C0392B",
    ]
    fig, ax = plt.subplots(figsize=(6, max(2.5, len(categorias) * 0.55)), dpi=130)
    barras = ax.barh(
        categorias, valores,
        color=colores_barras[:len(categorias)],
        edgecolor="white", height=0.6,
    )
    max_val = max(valores) if valores else 1
    for barra, val in zip(barras, valores):
        ax.text(
            val + max_val * 0.02,
            barra.get_y() + barra.get_height() / 2,
            _fmt_dinero(val),
            va="center", ha="left", fontsize=7.5, color="#2C3E50",
        )
    ax.set_xlabel("Monto ($)", fontsize=8, color="#5D6D7E")
    ax.set_title(titulo, fontsize=10, fontweight="bold", color="#2C3E50", pad=10)
    ax.invert_yaxis()
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(axis="y", labelsize=8)
    ax.tick_params(axis="x", labelsize=7)
    ax.set_xlim(0, max_val * 1.25)
    fig.patch.set_facecolor("white")
    plt.tight_layout()
    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return buf


def _grafico_linea_diaria(gastos_mes: list, mes: int, anio: int) -> io.BytesIO:
    import calendar
    gasto_por_dia = defaultdict(float)
    for g in gastos_mes:
        try:
            fecha = datetime.date.fromisoformat(g["fecha"])
            gasto_por_dia[fecha.day] += float(g.get("monto", 0))
        except (KeyError, ValueError):
            pass
    dias_mes = calendar.monthrange(anio, mes)[1]
    dias = list(range(1, dias_mes + 1))
    acumulado = []
    total = 0
    for d in dias:
        total += gasto_por_dia.get(d, 0)
        acumulado.append(total)
    fig, ax = plt.subplots(figsize=(6.5, 2.8), dpi=130)
    ax.fill_between(dias, acumulado, alpha=0.15, color="#2980B9")
    ax.plot(dias, acumulado, color="#2980B9", linewidth=2,
            marker="o", markersize=3.5, markerfacecolor="#E74C3C")
    ax.set_xlabel("Dia del mes", fontsize=8, color="#5D6D7E")
    ax.set_ylabel("Acumulado ($)", fontsize=8, color="#5D6D7E")
    ax.set_title(f"Evolucion del gasto - {_nombre_mes(mes)} {anio}",
                 fontsize=10, fontweight="bold", color="#2C3E50", pad=10)
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(labelsize=7)
    ax.set_xlim(1, dias_mes)
    fig.patch.set_facecolor("white")
    plt.tight_layout()
    buf = io.BytesIO()
    plt.savefig(buf, format="png", bbox_inches="tight", facecolor="white")
    plt.close(fig)
    buf.seek(0)
    return buf


# =============================================================================
# COMPONENTES DE TABLA
# =============================================================================

def _tabla_gastos(gastos: list, estilos: dict, mostrar_mes: bool = False) -> Table:
    encabezados = ["#", "Fecha", "Categoria", "Descripcion", "Monto"]
    if mostrar_mes:
        col_widths = [1*cm, 2.3*cm, 3.5*cm, 7.5*cm, 2.7*cm]
    else:
        col_widths = [0.8*cm, 2.3*cm, 3.8*cm, 7.5*cm, 2.6*cm]

    data = [encabezados]
    for i, g in enumerate(gastos, start=1):
        try:
            fecha_fmt = datetime.date.fromisoformat(g["fecha"]).strftime("%d/%m/%Y")
        except (KeyError, ValueError):
            fecha_fmt = g.get("fecha", "-")
        descripcion = g.get("descripcion", g.get("detalle", "-"))
        if len(descripcion) > 55:
            descripcion = descripcion[:52] + "..."
        data.append([
            str(i),
            fecha_fmt,
            g.get("categoria", "Sin categoria"),
            descripcion,
            _fmt_dinero(float(g.get("monto", 0))),
        ])

    estilo = TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), Paleta.PRIMARIO),
        ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, 0), 8.5),
        ("ALIGN",         (0, 0), (-1, 0), "CENTER"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
        ("TOPPADDING",    (0, 0), (-1, 0), 7),
        ("FONTNAME",      (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE",      (0, 1), (-1, -1), 8),
        ("ALIGN",         (0, 1), (0, -1), "CENTER"),
        ("ALIGN",         (1, 1), (1, -1), "CENTER"),
        ("ALIGN",         (-1, 1), (-1, -1), "RIGHT"),
        ("TOPPADDING",    (0, 1), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 5),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
        ("GRID",          (0, 0), (-1, -1), 0.4, Paleta.BORDE),
        ("LINEBELOW",     (0, 0), (-1, 0), 1, Paleta.SECUNDARIO),
        ("ROWBACKGROUNDS",(0, 1), (-1, -1), [Paleta.FILA_IMPAR, Paleta.FILA_PAR]),
        ("VALIGN",        (0, 0), (-1, -1), "MIDDLE"),
    ])
    tabla = Table(data, colWidths=col_widths, repeatRows=1)
    tabla.setStyle(estilo)
    return tabla


def _tabla_resumen_categorias(totales: dict, estilos: dict) -> Table:
    gran_total = sum(totales.values()) or 1
    data = [["Categoria", "Total gastado", "% del total", "Proporcion"]]
    for cat, monto in sorted(totales.items(), key=lambda x: x[1], reverse=True):
        pct = (monto / gran_total) * 100
        bloques = int(pct / 5)
        barra   = "=" * bloques + "-" * (20 - bloques)
        data.append([cat, _fmt_dinero(monto), f"{pct:.1f}%", barra])
    data.append(["TOTAL", _fmt_dinero(gran_total), "100%", ""])

    estilo = TableStyle([
        ("BACKGROUND",    (0, 0), (-1, 0), Paleta.SECUNDARIO),
        ("TEXTCOLOR",     (0, 0), (-1, 0), colors.white),
        ("FONTNAME",      (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",      (0, 0), (-1, 0), 8.5),
        ("ALIGN",         (0, 0), (-1, 0), "CENTER"),
        ("BOTTOMPADDING", (0, 0), (-1, 0), 7),
        ("TOPPADDING",    (0, 0), (-1, 0), 7),
        ("FONTNAME",      (0, 1), (-1, -2), "Helvetica"),
        ("FONTSIZE",      (0, 1), (-1, -2), 8),
        ("ALIGN",         (1, 1), (2, -1), "RIGHT"),
        ("ALIGN",         (3, 1), (3, -2), "LEFT"),
        ("TOPPADDING",    (0, 1), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 1), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 7),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 7),
        ("ROWBACKGROUNDS",(0, 1), (-1, -2), [Paleta.FILA_IMPAR, Paleta.FILA_PAR]),
        ("GRID",          (0, 0), (-1, -1), 0.4, Paleta.BORDE),
        ("BACKGROUND",    (0, -1), (-1, -1), Paleta.PRIMARIO),
        ("TEXTCOLOR",     (0, -1), (-1, -1), colors.white),
        ("FONTNAME",      (0, -1), (-1, -1), "Helvetica-Bold"),
        ("FONTSIZE",      (0, -1), (-1, -1), 9),
        ("LINEABOVE",     (0, -1), (-1, -1), 1.5, Paleta.SECUNDARIO),
    ])
    tabla = Table(data, colWidths=[5*cm, 3.2*cm, 2.3*cm, 6.5*cm], repeatRows=1)
    tabla.setStyle(estilo)
    return tabla


def _tarjeta_kpi(titulo: str, valor: str, estilos: dict, color=None) -> Table:
    color = color or Paleta.SECUNDARIO
    data = [
        [Paragraph(valor, estilos["dato_grande"])],
        [Paragraph(titulo, estilos["etiqueta_kpi"])],
    ]
    estilo = TableStyle([
        ("BOX",           (0, 0), (-1, -1), 1.5, color),
        ("TOPPADDING",    (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ("LEFTPADDING",   (0, 0), (-1, -1), 6),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 6),
        ("BACKGROUND",    (0, 0), (-1, -1), colors.HexColor("#F0F8FF")),
        ("LINEBELOW",     (0, 0), (0, 0), 3, color),
        ("ALIGN",         (0, 0), (-1, -1), "CENTER"),
    ])
    t = Table(data, colWidths=[4.4*cm])
    t.setStyle(estilo)
    return t


def _fila_kpis(kpis: list, estilos: dict) -> Table:
    celdas = [_tarjeta_kpi(titulo, valor, estilos, color) for titulo, valor, color in kpis]
    fila = Table([celdas], colWidths=[4.6*cm] * len(celdas), hAlign="CENTER")
    fila.setStyle(TableStyle([
        ("VALIGN",       (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING",  (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return fila


# =============================================================================
# ENCABEZADO Y PIE DE PAGINA
# =============================================================================

def _make_header_footer(titulo_doc: str, usuario: str):
    def on_page(canvas, doc):
        ancho, alto = A4
        canvas.saveState()
        # Encabezado
        canvas.setFillColor(Paleta.FONDO_HEADER)
        canvas.rect(0, alto - 1.5*cm, ancho, 1.5*cm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica-Bold", 10)
        canvas.drawString(1.5*cm, alto - 1.1*cm, "FinanzApp Personal")
        canvas.setFont("Helvetica", 8)
        canvas.drawRightString(ancho - 1.5*cm, alto - 1.1*cm, titulo_doc)
        # Pie
        canvas.setFillColor(Paleta.PRIMARIO)
        canvas.rect(0, 0, ancho, 0.9*cm, fill=1, stroke=0)
        canvas.setFillColor(colors.white)
        canvas.setFont("Helvetica", 7)
        fecha_gen = datetime.datetime.now().strftime("%d/%m/%Y %H:%M")
        canvas.drawString(1.5*cm, 0.28*cm,
                          f"Generado el {fecha_gen}  |  Usuario: {usuario}")
        canvas.drawRightString(ancho - 1.5*cm, 0.28*cm, f"Pagina {doc.page}")
        canvas.restoreState()
    return on_page


# =============================================================================
# FUNCION 1: REPORTE MENSUAL
# =============================================================================

def generar_reporte_mensual(
    gastos: list,
    usuario: dict,
    mes: int,
    anio: int,
    ruta_salida: str = None,
    presupuesto_mes: float = 0.0,
) -> str:
    nombre_usuario = (
        f"{usuario.get('nombre', '')} {usuario.get('apellido', '')}".strip()
        or "Usuario"
    )
    gastos_mes  = _filtrar_por_mes(gastos, mes, anio)
    totales     = _agrupar_por_categoria(gastos_mes)
    gran_total  = sum(totales.values())
    cant_gastos = len(gastos_mes)
    promedio    = gran_total / cant_gastos if cant_gastos else 0.0

    presupuesto_mes = presupuesto_mes or float(usuario.get("presupuesto_mensual", 0))
    ejecucion_pct   = (gran_total / presupuesto_mes * 100) if presupuesto_mes else 0.0

    if ruta_salida is None:
        os.makedirs("reportes", exist_ok=True)
        ruta_salida = f"reportes/reporte_{_nombre_mes(mes).lower()}_{anio}.pdf"

    titulo_doc = f"Reporte Mensual - {_nombre_mes(mes)} {anio}"
    doc = SimpleDocTemplate(
        ruta_salida, pagesize=A4,
        topMargin=2.2*cm, bottomMargin=1.5*cm,
        leftMargin=1.5*cm, rightMargin=1.5*cm,
        title=titulo_doc, author=nombre_usuario,
    )
    estilos = _estilos()
    story   = []

    # Encabezado del documento
    story.append(Spacer(1, 0.8*cm))
    story.append(Paragraph(titulo_doc, estilos["titulo_portada"]))
    story.append(Paragraph(f"Titular: <b>{nombre_usuario}</b>", estilos["subtitulo_portada"]))
    if usuario.get("cuil"):
        story.append(Paragraph(f"CUIL: {usuario['cuil']}", estilos["normal_gris"]))
    story.append(HRFlowable(width="100%", thickness=2, color=Paleta.SECUNDARIO,
                             spaceAfter=10, spaceBefore=6))

    # KPIs
    story.append(Paragraph("Resumen del periodo", estilos["seccion"]))
    kpis = [
        ("Total gastado",      _fmt_dinero(gran_total), Paleta.PELIGRO),
        ("Cantidad de gastos", str(cant_gastos),         Paleta.SECUNDARIO),
        ("Promedio por gasto", _fmt_dinero(promedio),    Paleta.ACENTO),
    ]
    if presupuesto_mes:
        color_ejec = (Paleta.PELIGRO if ejecucion_pct > 100
                      else Paleta.ADVERTENCIA if ejecucion_pct > 80
                      else Paleta.ACENTO)
        kpis.append(("Ejecucion presupuestal", f"{ejecucion_pct:.1f}%", color_ejec))
    story.append(_fila_kpis(kpis[:4], estilos))
    story.append(Spacer(1, 0.5*cm))

    if presupuesto_mes and ejecucion_pct > 100:
        story.append(Paragraph(
            f"ATENCION: Se supero el presupuesto mensual "
            f"({_fmt_dinero(gran_total)} de {_fmt_dinero(presupuesto_mes)}).",
            estilos["alerta"],
        ))
        story.append(Spacer(1, 0.3*cm))

    # Tabla por categoria
    if totales:
        story.append(Paragraph("Detalle por categoria", estilos["seccion"]))
        story.append(_tabla_resumen_categorias(totales, estilos))
        story.append(Spacer(1, 0.6*cm))

    # Graficos
    if totales:
        story.append(Paragraph("Graficos del periodo", estilos["seccion"]))
        buf_torta  = _grafico_torta(totales)
        buf_barras = _grafico_barras(totales)
        img_torta  = RLImage(buf_torta,  width=8.5*cm, height=6.5*cm)
        img_barras = RLImage(buf_barras, width=8.5*cm, height=6.5*cm)
        tabla_graficos = Table([[img_torta, img_barras]], colWidths=[9*cm, 9*cm])
        tabla_graficos.setStyle(TableStyle([
            ("ALIGN",  (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ]))
        story.append(tabla_graficos)
        story.append(Spacer(1, 0.4*cm))
        buf_linea = _grafico_linea_diaria(gastos_mes, mes, anio)
        story.append(RLImage(buf_linea, width=17*cm, height=5*cm))
        story.append(Spacer(1, 0.4*cm))

    # Listado detallado
    story.append(PageBreak())
    story.append(Paragraph("Listado detallado de gastos", estilos["seccion"]))
    if gastos_mes:
        gastos_ord = sorted(gastos_mes, key=lambda g: g.get("fecha", ""))
        story.append(_tabla_gastos(gastos_ord, estilos))
    else:
        story.append(Paragraph("No se registraron gastos en este periodo.", estilos["normal_gris"]))

    story.append(Spacer(1, 0.6*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=Paleta.BORDE))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph(
        f"Total del periodo: <b>{_fmt_dinero(gran_total)}</b>",
        ParagraphStyle("tot", fontSize=11, alignment=TA_RIGHT,
                       fontName="Helvetica-Bold", textColor=Paleta.PRIMARIO),
    ))

    on_page = _make_header_footer(titulo_doc, nombre_usuario)
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"[modulo_pdf] Reporte mensual generado: {os.path.abspath(ruta_salida)}")
    return os.path.abspath(ruta_salida)


# =============================================================================
# FUNCION 2: REPORTE POR CATEGORIA
# =============================================================================

def generar_reporte_categoria(
    gastos: list,
    categoria: str,
    usuario: dict,
    ruta_salida: str = None,
) -> str:
    nombre_usuario = (
        f"{usuario.get('nombre', '')} {usuario.get('apellido', '')}".strip()
        or "Usuario"
    )
    gastos_cat = [
        g for g in gastos
        if g.get("categoria", "").strip().lower() == categoria.strip().lower()
    ]
    gran_total = sum(float(g.get("monto", 0)) for g in gastos_cat)
    cant       = len(gastos_cat)
    promedio   = gran_total / cant if cant else 0.0

    totales_mes = defaultdict(float)
    for g in gastos_cat:
        try:
            f = datetime.date.fromisoformat(g["fecha"])
            totales_mes[f"{_nombre_mes(f.month)} {f.year}"] += float(g.get("monto", 0))
        except (KeyError, ValueError):
            pass

    if ruta_salida is None:
        os.makedirs("reportes", exist_ok=True)
        slug = categoria.lower().replace(" ", "_")
        ruta_salida = f"reportes/reporte_categoria_{slug}.pdf"

    titulo_doc = f"Reporte por Categoria - {categoria}"
    doc = SimpleDocTemplate(
        ruta_salida, pagesize=A4,
        topMargin=2.2*cm, bottomMargin=1.5*cm,
        leftMargin=1.5*cm, rightMargin=1.5*cm,
        title=titulo_doc, author=nombre_usuario,
    )
    estilos = _estilos()
    story   = []

    story.append(Spacer(1, 0.8*cm))
    story.append(Paragraph(titulo_doc, estilos["titulo_portada"]))
    story.append(Paragraph(f"Titular: <b>{nombre_usuario}</b>", estilos["subtitulo_portada"]))
    story.append(HRFlowable(width="100%", thickness=2, color=Paleta.SECUNDARIO,
                             spaceAfter=10, spaceBefore=6))

    story.append(Paragraph("Resumen de la categoria", estilos["seccion"]))
    story.append(_fila_kpis([
        ("Total historico",    _fmt_dinero(gran_total), Paleta.PELIGRO),
        ("Cantidad de gastos", str(cant),               Paleta.SECUNDARIO),
        ("Promedio por gasto", _fmt_dinero(promedio),   Paleta.ACENTO),
    ], estilos))
    story.append(Spacer(1, 0.5*cm))

    if totales_mes:
        story.append(Paragraph("Evolucion mensual", estilos["seccion"]))
        buf_mes = _grafico_barras(dict(totales_mes), titulo=f"Gasto en {categoria} por mes")
        img_mes = RLImage(buf_mes, width=15*cm, height=max(4*cm, len(totales_mes) * 0.7*cm))
        story.append(img_mes)
        story.append(Spacer(1, 0.5*cm))

    story.append(Paragraph("Detalle de gastos", estilos["seccion"]))
    if gastos_cat:
        gastos_ord = sorted(gastos_cat, key=lambda g: g.get("fecha", ""))
        story.append(_tabla_gastos(gastos_ord, estilos))
    else:
        story.append(Paragraph("No hay gastos en esta categoria.", estilos["normal_gris"]))

    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph(
        f"Total categoria: <b>{_fmt_dinero(gran_total)}</b>",
        ParagraphStyle("tot", fontSize=11, alignment=TA_RIGHT,
                       fontName="Helvetica-Bold", textColor=Paleta.PRIMARIO),
    ))

    on_page = _make_header_footer(titulo_doc, nombre_usuario)
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"[modulo_pdf] Reporte de categoria generado: {os.path.abspath(ruta_salida)}")
    return os.path.abspath(ruta_salida)


# =============================================================================
# FUNCION 3: LISTADO COMPLETO
# =============================================================================

def exportar_listado_gastos(
    gastos: list,
    usuario: dict,
    ruta_salida: str = None,
) -> str:
    nombre_usuario = (
        f"{usuario.get('nombre', '')} {usuario.get('apellido', '')}".strip()
        or "Usuario"
    )
    if ruta_salida is None:
        os.makedirs("reportes", exist_ok=True)
        ruta_salida = "reportes/listado_completo_gastos.pdf"

    gastos_ord = sorted(gastos, key=lambda g: g.get("fecha", ""))
    gran_total = sum(float(g.get("monto", 0)) for g in gastos_ord)
    totales_cat = _agrupar_por_categoria(gastos_ord)
    titulo_doc  = "Listado Completo de Gastos"

    doc = SimpleDocTemplate(
        ruta_salida, pagesize=A4,
        topMargin=2.2*cm, bottomMargin=1.5*cm,
        leftMargin=1.5*cm, rightMargin=1.5*cm,
        title=titulo_doc, author=nombre_usuario,
    )
    estilos = _estilos()
    story   = []

    story.append(Spacer(1, 0.8*cm))
    story.append(Paragraph(titulo_doc, estilos["titulo_portada"]))
    story.append(Paragraph(f"Titular: <b>{nombre_usuario}</b>", estilos["subtitulo_portada"]))
    story.append(HRFlowable(width="100%", thickness=2, color=Paleta.SECUNDARIO,
                             spaceAfter=10, spaceBefore=4))

    story.append(_fila_kpis([
        ("Total historico",      _fmt_dinero(gran_total),  Paleta.PELIGRO),
        ("Cantidad de gastos",   str(len(gastos_ord)),      Paleta.SECUNDARIO),
        ("Categorias distintas", str(len(totales_cat)),     Paleta.ACENTO),
    ], estilos))
    story.append(Spacer(1, 0.5*cm))

    story.append(Paragraph("Todos los gastos registrados", estilos["seccion"]))
    if gastos_ord:
        story.append(_tabla_gastos(gastos_ord, estilos, mostrar_mes=True))
    else:
        story.append(Paragraph("No hay gastos registrados.", estilos["normal_gris"]))

    story.append(Spacer(1, 0.5*cm))
    story.append(HRFlowable(width="100%", thickness=0.5, color=Paleta.BORDE))
    story.append(Spacer(1, 0.2*cm))
    story.append(Paragraph(
        f"Gran total: <b>{_fmt_dinero(gran_total)}</b>",
        ParagraphStyle("tot", fontSize=12, alignment=TA_RIGHT,
                       fontName="Helvetica-Bold", textColor=Paleta.PRIMARIO),
    ))

    on_page = _make_header_footer(titulo_doc, nombre_usuario)
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print(f"[modulo_pdf] Listado completo generado: {os.path.abspath(ruta_salida)}")
    return os.path.abspath(ruta_salida)


# =============================================================================
# BLOQUE DE PRUEBA
# =============================================================================

if __name__ == "__main__":
    import random
    random.seed(42)

    usuario_demo = {
        "nombre": "Maria",
        "apellido": "Del Valle",
        "cuil": "27-38291045-3",
        "presupuesto_mensual": 85000.0,
    }
    categorias_demo = ["Comida", "Transporte", "Ocio", "Salud", "Educacion", "Hogar"]
    descripciones   = [
        "Supermercado", "Uber", "Netflix", "Farmacia", "Libro",
        "Ferreteria", "McDonalds", "SUBE", "Steam", "Turno medico",
    ]
    gastos_demo = []
    for i in range(45):
        mes_g = random.choice([4, 5])
        gastos_demo.append({
            "id": i + 1,
            "monto": round(random.uniform(200, 12000), 2),
            "categoria": random.choice(categorias_demo),
            "fecha": f"2025-{mes_g:02d}-{random.randint(1, 28):02d}",
            "descripcion": random.choice(descripciones),
        })

    os.makedirs("reportes", exist_ok=True)

    generar_reporte_mensual(gastos_demo, usuario_demo, mes=5, anio=2025)
    generar_reporte_categoria(gastos_demo, "Comida", usuario_demo)
    exportar_listado_gastos(gastos_demo, usuario_demo)