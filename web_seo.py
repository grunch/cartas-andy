"""Genera la versión indexable de este blog (grunch/cartas-andy).

Toma plantilla.html y, para las cartas ya publicadas (las anteriores a proximo_anio),
escribe una página estática por carta (/<año>/), el inicio con la última carta
prerenderizada, sitemap.xml, feed.xml (RSS) y robots.txt. El blog sigue siendo
el mismo: el JavaScript de la plantilla toma el control apenas carga.

Uso: python3 web_seo.py            (genera en este mismo repo)
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import html
import json
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SITIO = "https://hasta2050.xyz"
NOMBRE = "Cartas de Andy"
AUTOR = "Andy Marchetti"
DESCRIPCION_SITIO = ("Las cartas que Andy, un desarrollador venezolano en Villa Crespo, "
                     "le escribe a su hermano Gabo: una por año, cada diciembre, de 2026 a 2050.")
IMAGEN = f"{SITIO}/og.png"
LARGO_DESCRIPCION = 155
RAIZ = Path(__file__).resolve().parent

MARCA_SEO = re.compile(r"<!--seo-->.*?<!--/seo-->", re.S)
LECTOR_VACIO = '<section id="lector" aria-live="polite"></section>'
INDICE_VACIO = '<ol id="indice" reversed></ol>'
POSDATA = re.compile(r"^(P\.?\s?D\.?|PD[.:])", re.I)
ITALICA = re.compile(r"\*([^*\n]+)\*")

FechaPublicacion = Callable[[Path, int], str]


@dataclass(frozen=True)
class Carta:
    fecha: str | None
    cuerpo: tuple[str, ...]
    posdatas: tuple[str, ...]


# ---------- lectura ----------

def parsear(crudo: str) -> Carta | None:
    """Misma lógica que parsear() en index.html."""
    bloques = [b.strip() for b in re.split(r"\n{2,}", crudo.replace("\r", "")) if b.strip()]
    if not bloques:
        return None
    fecha = None
    if bloques[0].startswith("Buenos Aires, ") and len(bloques[0]) < 120:
        fecha, bloques = bloques[0], bloques[1:]
    parrafos = [b.replace("\n", " ") for b in bloques]
    return Carta(
        fecha=fecha,
        cuerpo=tuple(p for p in parrafos if not POSDATA.match(p)),
        posdatas=tuple(p for p in parrafos if POSDATA.match(p)),
    )


def texto_plano(parrafo: str) -> str:
    return ITALICA.sub(r"\1", parrafo)


def descripcion(carta: Carta, largo: int = LARGO_DESCRIPCION) -> str:
    largos = [p for p in carta.cuerpo if len(p) > 80]
    base = " ".join(texto_plano(largos[0] if largos else " ".join(carta.cuerpo)).split())
    if len(base) <= largo:
        return base
    corte = base.rfind(" ", 0, largo)
    return base[: corte if corte > largo // 2 else largo].rstrip(",;:") + "…"


def cartas_publicadas(destino: Path) -> dict[int, Carta]:
    estado = json.loads((destino / "estado.json").read_text(encoding="utf-8"))
    proximo = int(estado.get("proximo_anio", 0))
    cartas = {}
    for archivo in sorted((destino / "cartas").glob("*.md")):
        if not archivo.stem.isdigit() or int(archivo.stem) >= proximo:
            continue
        carta = parsear(archivo.read_text(encoding="utf-8"))
        if carta:
            cartas[int(archivo.stem)] = carta
    return cartas


def fecha_publicacion_git(destino: Path, anio: int) -> str:
    """Fecha del commit que publicó la carta; hoy si todavía no se commiteó."""
    resultado = subprocess.run(
        ["git", "log", "-1", "--format=%cs", "--", f"cartas/{anio}.md"],
        cwd=destino, capture_output=True, text=True, check=False,
    )
    salida = resultado.stdout.strip()
    return salida if resultado.returncode == 0 and salida else dt.date.today().isoformat()


# ---------- HTML ----------

def con_italicas(parrafo: str) -> str:
    return ITALICA.sub(r"<em>\1</em>", html.escape(parrafo, quote=False))


def titulo_carta(anio: int) -> str:
    return f"Carta de diciembre de {anio}"


def url_carta(anio: int) -> str:
    return f"{SITIO}/{anio}/"


def html_carta(anio: int, carta: Carta) -> str:
    partes = [f'<article class="carta"><h2 hidden>{titulo_carta(anio)}</h2>']
    if carta.fecha:
        partes.append(f'<p class="fecha">{con_italicas(carta.fecha)}</p>')
    partes.append('<div class="texto">' + "".join(f"<p>{con_italicas(p)}</p>" for p in carta.cuerpo) + "</div>")
    if carta.posdatas:
        partes.append('<div class="posdata texto">' +
                      "".join(f"<p>{con_italicas(p)}</p>" for p in carta.posdatas) + "</div>")
    partes.append("</article>")
    return "".join(partes)


def html_indice(cartas: dict[int, Carta]) -> str:
    return "".join(
        f'<li><a href="/{anio}/"><span class="anio">Diciembre {anio}</span>'
        f'<span class="extracto">{html.escape(descripcion(cartas[anio], 92))}</span></a></li>'
        for anio in sorted(cartas, reverse=True)
    )


def json_ld(datos: dict) -> str:
    texto = json.dumps(datos, ensure_ascii=False, indent=2).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{texto}\n</script>'


def head_seo(titulo: str, desc: str, url: str, tipo: str, extra: list[str], datos: dict,
             base: bool = False) -> str:
    """base=True para las páginas /<año>/: las rutas relativas (favicon, fetch) apuntan a la raíz."""
    t, d = html.escape(titulo), html.escape(desc)
    return "\n".join([
        *(['<base href="/">'] if base else []),
        f"<title>{t}</title>",
        f'<meta name="description" content="{d}">',
        f'<link rel="canonical" href="{url}">',
        '<meta name="robots" content="index, follow, max-image-preview:large">',
        f'<meta name="author" content="{AUTOR}">',
        '<meta name="theme-color" content="#13294B">',
        '<link rel="icon" href="favicon.svg" type="image/svg+xml">',
        f'<link rel="alternate" type="application/rss+xml" title="{NOMBRE}" href="{SITIO}/feed.xml">',
        f'<meta property="og:site_name" content="{NOMBRE}">',
        '<meta property="og:locale" content="es_AR">',
        f'<meta property="og:type" content="{tipo}">',
        f'<meta property="og:title" content="{t}">',
        f'<meta property="og:description" content="{d}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:image" content="{IMAGEN}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{NOMBRE}: una carta por año, de 2026 a 2050">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{t}">',
        f'<meta name="twitter:description" content="{d}">',
        f'<meta name="twitter:image" content="{IMAGEN}">',
        *extra,
        json_ld(datos),
    ])


def datos_blog(cartas: dict[int, Carta], fechas: dict[int, str]) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "Blog",
        "name": NOMBRE,
        "description": DESCRIPCION_SITIO,
        "url": f"{SITIO}/",
        "inLanguage": "es",
        "image": IMAGEN,
        "author": {"@type": "Person", "name": AUTOR},
        "blogPost": [
            {"@type": "BlogPosting", "headline": titulo_carta(a), "url": url_carta(a),
             "datePublished": fechas[a]}
            for a in sorted(cartas, reverse=True)
        ],
    }


def datos_carta(anio: int, carta: Carta, fecha: str) -> dict:
    return {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": titulo_carta(anio),
        "description": descripcion(carta),
        "url": url_carta(anio),
        "mainEntityOfPage": url_carta(anio),
        "datePublished": fecha,
        "dateModified": fecha,
        "inLanguage": "es",
        "image": IMAGEN,
        "wordCount": sum(len(p.split()) for p in carta.cuerpo + carta.posdatas),
        "author": {"@type": "Person", "name": AUTOR},
        "publisher": {"@type": "Person", "name": AUTOR},
        "isPartOf": {"@type": "Blog", "name": NOMBRE, "url": f"{SITIO}/"},
    }


def rellenar(plantilla: str, seo: str, lector: str, indice: str) -> str:
    if not MARCA_SEO.search(plantilla) or LECTOR_VACIO not in plantilla or INDICE_VACIO not in plantilla:
        raise ValueError("La plantilla no tiene los marcadores <!--seo-->, #lector o #indice.")
    pagina = MARCA_SEO.sub(lambda _: seo, plantilla, count=1)
    pagina = pagina.replace(LECTOR_VACIO, f'<section id="lector" aria-live="polite">{lector}</section>', 1)
    return pagina.replace(INDICE_VACIO, f'<ol id="indice" reversed>{indice}</ol>', 1)


# ---------- archivos auxiliares ----------

def sitemap(fechas: dict[int, str]) -> str:
    ultima = max(fechas.values(), default=None)
    urls = [(f"{SITIO}/", ultima)] + [(url_carta(a), fechas[a]) for a in sorted(fechas)]
    filas = "".join(
        f"  <url><loc>{loc}</loc>" + (f"<lastmod>{fecha}</lastmod>" if fecha else "") + "</url>\n"
        for loc, fecha in urls
    )
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + filas + "</urlset>\n")


def fecha_rfc822(fecha: str) -> str:
    momento = dt.datetime.combine(dt.date.fromisoformat(fecha), dt.time(6),
                                  tzinfo=dt.timezone(dt.timedelta(hours=-3)))
    return email.utils.format_datetime(momento)


def feed(cartas: dict[int, Carta], fechas: dict[int, str]) -> str:
    items = "".join(
        "  <item>\n"
        f"    <title>{titulo_carta(a)}</title>\n"
        f"    <link>{url_carta(a)}</link>\n"
        f'    <guid isPermaLink="true">{url_carta(a)}</guid>\n'
        f"    <pubDate>{fecha_rfc822(fechas[a])}</pubDate>\n"
        f"    <description>{html.escape(html_carta(a, cartas[a]))}</description>\n"
        "  </item>\n"
        for a in sorted(cartas, reverse=True)
    )
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<rss version="2.0" '
            'xmlns:atom="http://www.w3.org/2005/Atom">\n<channel>\n'
            f"  <title>{NOMBRE}</title>\n  <link>{SITIO}/</link>\n"
            f"  <description>{html.escape(DESCRIPCION_SITIO)}</description>\n"
            "  <language>es</language>\n"
            f'  <atom:link href="{SITIO}/feed.xml" rel="self" type="application/rss+xml"/>\n'
            + items + "</channel>\n</rss>\n")


def robots() -> str:
    return f"User-agent: *\nAllow: /\n\nSitemap: {SITIO}/sitemap.xml\n"


# ---------- orquestación ----------

def escribir_paginas(base: str, destino: Path, cartas: dict[int, Carta], fechas: dict[int, str]) -> None:
    indice = html_indice(cartas)
    for anio, carta in cartas.items():
        extra = [f'<meta property="article:published_time" content="{fechas[anio]}">',
                 f'<meta property="article:author" content="{AUTOR}">']
        seo = head_seo(f"{titulo_carta(anio)} — {NOMBRE}", descripcion(carta), url_carta(anio),
                       "article", extra, datos_carta(anio, carta, fechas[anio]), base=True)
        (destino / str(anio)).mkdir(exist_ok=True)
        (destino / str(anio) / "index.html").write_text(
            rellenar(base, seo, html_carta(anio, carta), indice), encoding="utf-8")
    ultima = html_carta(max(cartas), cartas[max(cartas)]) if cartas else ""
    seo = head_seo(f"{NOMBRE} — una carta por año, de 2026 a 2050", DESCRIPCION_SITIO,
                   f"{SITIO}/", "website", [], datos_blog(cartas, fechas))
    (destino / "index.html").write_text(rellenar(base, seo, ultima, indice), encoding="utf-8")


def borrar_paginas_viejas(destino: Path, cartas: dict[int, Carta]) -> None:
    for carpeta in destino.iterdir():
        if carpeta.is_dir() and re.fullmatch(r"\d{4}", carpeta.name) and int(carpeta.name) not in cartas:
            shutil.rmtree(carpeta)


def generar(plantilla: Path, destino: Path,
            fecha_publicacion: FechaPublicacion = fecha_publicacion_git) -> None:
    base = plantilla.read_text(encoding="utf-8")
    cartas = cartas_publicadas(destino)
    fechas = {anio: fecha_publicacion(destino, anio) for anio in cartas}
    borrar_paginas_viejas(destino, cartas)
    escribir_paginas(base, destino, cartas, fechas)
    (destino / "sitemap.xml").write_text(sitemap(fechas), encoding="utf-8")
    (destino / "feed.xml").write_text(feed(cartas, fechas), encoding="utf-8")
    (destino / "robots.txt").write_text(robots(), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--destino", type=Path, default=RAIZ, help="carpeta de la web (por defecto, este repo)")
    parser.add_argument("--plantilla", type=Path, default=RAIZ / "plantilla.html")
    args = parser.parse_args(argv)
    generar(args.plantilla.resolve(), args.destino.expanduser().resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
