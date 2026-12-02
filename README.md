# Cartas de Andy

Las cartas que Andy le escribe a su hermano Gabo, una por año, cada diciembre,
desde Villa Crespo. Web: https://hasta2050.xyz

Las cartas se generan en otro repo; un cron publica una por semana (jueves 6:00 ART)
copiando `cartas/<año>.md`, avanzando `estado.json` y corriendo `web_seo.py`.
No edites a mano `cartas/`, `estado.json` ni los archivos generados.

| Archivo | Qué es |
|---|---|
| `plantilla.html` | El blog (diseño + JS). **Los cambios de diseño van acá.** |
| `web_seo.py` | Genera `index.html`, `/<año>/index.html`, `sitemap.xml`, `feed.xml` y `robots.txt` |
| `og.png`, `favicon.svg` | Imagen para redes y favicon |

Cada carta tiene su URL (`/2027/`) con título, descripción, Open Graph, JSON-LD
(`BlogPosting`) y el texto prerenderizado; después el JS toma el control como siempre.

```bash
python3 web_seo.py                              # regenerar tras tocar plantilla.html
python3 -m unittest discover -s tests -t .      # tests
python3 -m http.server                          # → http://localhost:8000
```
