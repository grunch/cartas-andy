import json
import tempfile
import unittest
from pathlib import Path

import web_seo

CARTA = """Buenos Aires, 20 de diciembre de 2026

Gabo, hermano:

Te dije que esto me parecía una *ladilla* y aquí estoy igual, cumpliendo con la carta del año, como el nono.

Segundo párrafo con <etiquetas> & cosas que hay que escapar en el HTML final.

PD: El potus sigue vivo.
"""

PLANTILLA = """<!doctype html>
<html lang="es">
<head>
<!--seo-->
<title>Cartas de Andy</title>
<!--/seo-->
</head>
<body>
<ol id="indice" reversed></ol>
<section id="lector" aria-live="polite"></section>
</body>
</html>
"""


def fecha_fija(_destino, _anio):
    return "2026-12-03"


class TestParsear(unittest.TestCase):
    def test_separa_fecha_cuerpo_y_posdatas(self):
        carta = web_seo.parsear(CARTA)

        self.assertEqual(carta.fecha, "Buenos Aires, 20 de diciembre de 2026")
        self.assertEqual(carta.cuerpo[0], "Gabo, hermano:")
        self.assertEqual(len(carta.cuerpo), 3)
        self.assertEqual(carta.posdatas, ("PD: El potus sigue vivo.",))

    def test_texto_vacio_devuelve_none(self):
        self.assertIsNone(web_seo.parsear("  \n\n "))

    def test_carta_sin_fecha_deja_fecha_en_none(self):
        carta = web_seo.parsear("Gabo:\n\nHola.")

        self.assertIsNone(carta.fecha)
        self.assertEqual(carta.cuerpo, ("Gabo:", "Hola."))


class TestDescripcion(unittest.TestCase):
    def test_usa_el_primer_parrafo_largo_sin_asteriscos(self):
        descripcion = web_seo.descripcion(web_seo.parsear(CARTA))

        self.assertTrue(descripcion.startswith("Te dije que esto me parecía una ladilla"))
        self.assertNotIn("*", descripcion)

    def test_corta_en_palabra_y_agrega_puntos_suspensivos(self):
        carta = web_seo.parsear("palabra " * 60)

        descripcion = web_seo.descripcion(carta, largo=50)

        self.assertLessEqual(len(descripcion), 51)
        self.assertTrue(descripcion.endswith("palabra…"))

    def test_texto_corto_queda_entero(self):
        self.assertEqual(web_seo.descripcion(web_seo.parsear("Hola, Gabo.")), "Hola, Gabo.")


class TestGenerar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        raiz = Path(self.tmp.name)
        self.plantilla = raiz / "plantilla.html"
        self.plantilla.write_text(PLANTILLA, encoding="utf-8")
        self.destino = raiz / "web"
        (self.destino / "cartas").mkdir(parents=True)
        (self.destino / "cartas" / "2026.md").write_text(CARTA, encoding="utf-8")
        (self.destino / "cartas" / "2027.md").write_text(
            CARTA.replace("2026", "2027"), encoding="utf-8")
        (self.destino / "estado.json").write_text(json.dumps({"proximo_anio": 2027}))

    def tearDown(self):
        self.tmp.cleanup()

    def generar(self):
        web_seo.generar(self.plantilla, self.destino, fecha_publicacion=fecha_fija)

    def leer(self, ruta):
        return (self.destino / ruta).read_text(encoding="utf-8")

    def test_solo_publica_cartas_anteriores_a_proximo_anio(self):
        self.generar()

        self.assertTrue((self.destino / "2026" / "index.html").exists())
        self.assertFalse((self.destino / "2027").exists())
        self.assertNotIn("2027", self.leer("sitemap.xml"))
        self.assertNotIn("2027", self.leer("feed.xml"))

    def test_pagina_de_carta_tiene_seo_propio_y_texto_prerenderizado(self):
        self.generar()

        html = self.leer("2026/index.html")
        self.assertIn("<title>Carta de diciembre de 2026 — Cartas de Andy</title>", html)
        self.assertIn('<link rel="canonical" href="https://hasta2050.xyz/2026/">', html)
        self.assertIn('<base href="/">', html)
        self.assertIn('<meta property="og:type" content="article">', html)
        self.assertIn('"@type": "BlogPosting"', html)
        self.assertIn('"datePublished": "2026-12-03"', html)
        self.assertIn("<em>ladilla</em>", html)
        self.assertIn("&lt;etiquetas&gt; &amp; cosas", html)
        self.assertNotIn("<!--seo-->", html)

    def test_inicio_prerenderiza_la_ultima_carta_y_el_indice(self):
        self.generar()

        html = self.leer("index.html")
        self.assertIn('<link rel="canonical" href="https://hasta2050.xyz/">', html)
        self.assertIn('"@type": "Blog"', html)
        self.assertIn('<a href="/2026/">', html)
        self.assertIn("El potus sigue vivo", html)
        self.assertNotIn('<base href="/">', html)

    def test_sitemap_feed_y_robots(self):
        self.generar()

        sitemap = self.leer("sitemap.xml")
        self.assertIn("<loc>https://hasta2050.xyz/</loc>", sitemap)
        self.assertIn("<loc>https://hasta2050.xyz/2026/</loc>", sitemap)
        self.assertIn("<lastmod>2026-12-03</lastmod>", sitemap)
        feed = self.leer("feed.xml")
        self.assertIn("<title>Carta de diciembre de 2026</title>", feed)
        self.assertIn("<link>https://hasta2050.xyz/2026/</link>", feed)
        self.assertIn("Thu, 03 Dec 2026", feed)
        self.assertIn("Sitemap: https://hasta2050.xyz/sitemap.xml", self.leer("robots.txt"))

    def test_al_reiniciar_borra_paginas_de_cartas_que_ya_no_estan(self):
        (self.destino / "2031").mkdir()
        (self.destino / "2031" / "index.html").write_text("vieja")

        self.generar()

        self.assertFalse((self.destino / "2031").exists())

    def test_falla_si_la_plantilla_no_tiene_los_marcadores(self):
        self.plantilla.write_text("<html></html>", encoding="utf-8")

        with self.assertRaises(ValueError):
            self.generar()

    def test_sin_cartas_publicadas_genera_inicio_y_sitemap_basico(self):
        (self.destino / "estado.json").write_text(json.dumps({"proximo_anio": 2026}))

        self.generar()

        self.assertIn("<loc>https://hasta2050.xyz/</loc>", self.leer("sitemap.xml"))
        self.assertIn('"@type": "Blog"', self.leer("index.html"))


class TestPlantillaReal(unittest.TestCase):
    def test_la_plantilla_del_repo_tiene_los_marcadores(self):
        plantilla = (web_seo.RAIZ / "plantilla.html").read_text(encoding="utf-8")

        pagina = web_seo.rellenar(plantilla, "<title>x</title>", "<p>carta</p>", "<li>i</li>")

        self.assertIn("<title>x</title>", pagina)
        self.assertIn('aria-live="polite"><p>carta</p></section>', pagina)
        self.assertEqual(pagina.count("<title>"), 1)


class TestFechaPublicacionGit(unittest.TestCase):
    def test_sin_commit_usa_la_fecha_de_hoy(self):
        with tempfile.TemporaryDirectory() as tmp:
            fecha = web_seo.fecha_publicacion_git(Path(tmp), 2026)

        self.assertRegex(fecha, r"^\d{4}-\d{2}-\d{2}$")


if __name__ == "__main__":
    unittest.main()
