# Portfolio de Rubén Palacio

La web y el CV descargable se generan juntos a partir de [`data/portfolio.json`](data/portfolio.json). No edites el HTML ni el PDF generados.

## Actualizar el contenido

- Edita `profile` para cambiar presentación, ubicación, foto y contacto.
- Las listas de `sections` e `items` se muestran en el orden del archivo, respetando la columna lateral del CV. Para añadir una ficha, copia la estructura de otra de la misma sección. Escribe el título, y añade, cuando correspondan, subtítulo, fecha, descripción, detalles, tecnologías, enlaces e imágenes.
- Para reordenar una entrada, muévela dentro de su lista. Para quitarla, bórrala. Una sección sin entradas ni apartados desaparece de ambas salidas y de la navegación. Para integrar una sección dentro de otra, añade `"parent": "<id de la sección padre>"` (por ejemplo, Cursos dentro de Formación).
- Usa `https://` para webs externas. Añade capturas y documentos aptos para publicación en `img/`, y enlázalos como `img/archivo.ext` respetando las mayúsculas. Cada imagen necesita texto alternativo. Solo se publican los recursos referenciados, el icono del sitio y la verificación de Google. El CV muestra los enlaces a las capturas, sin incluir las galerías como imágenes.
- Todo lo que añadas aquí será público tras publicar. No subas documentos con DNI, direcciones privadas, datos de terceros ni capturas de paneles privados.

Habilidades y la descripción y enlaces de Reconocimientos se muestran solo en la web. El CV presenta Proyectos en la columna lateral como «Nombre - Tipo». Al añadir un proyecto, usa `"project_type": "Web"`, `"App"` o `"PWA"`; si no lo indicas, el CV muestra solo el nombre. Si la ficha tiene enlaces, el nombre lleva al primero.

En el CV, las fichas marcadas con `"cv_certification": true` aparecen en Certificaciones debajo de Proyectos. En el CV, las fichas marcadas con `"cv_featured": true` aparecen directamente en Formación. Cada una muestra el título, la entidad (primer valor del subtítulo) y el año cuando constan. La web muestra todos los cursos. La web separa Cursos y Certificaciones dentro de Formación, y conserva todos los detalles. Los enlaces de Cursos y Formación siguen en el portfolio, pero no se incluyen en el PDF. En Experiencia, `cv_summary` acorta una ficha solo en el PDF y `coaching_teams` agrupa los clubes: usa `title` para referenciar una ficha de la web o solo `label` para un equipo sin ficha propia. La web conserva el detalle y las fechas de los clubes agrupados. `coaching_since` indica desde cuándo ejerces.

## Generar y previsualizar

Se necesita Python 3.12 (o una versión compatible con las dependencias).

```sh
python -m venv .venv
source .venv/bin/activate     # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts/build.py
python -m http.server 8000 --directory build
```

Abre [`http://localhost:8000/portfolio/`](http://localhost:8000/portfolio/). El botón **Descargar CV** usa `CV_Ruben_Palacio.pdf` con ruta relativa, igual que en GitHub Pages. Ambos archivos están en `build/portfolio/`, que se vuelve a generar con un solo comando. Si falla el PDF, no se sustituye la salida anterior. Para probar cambios sin tocar la fuente: `python scripts/build.py --data /ruta/a/copia.json --output build/prueba`.

Pruebas:

```sh
python -m pip install -r requirements-test.txt
python -m playwright install chromium
python -m unittest discover -s tests -v
```

Puedes usar un Chromium existente con `PORTFOLIO_CHROMIUM=/ruta/a/chromium`. Las pruebas crean sus datos temporales fuera del repositorio y no requieren una cuenta.

## Publicación en GitHub Pages

**Solo para la primera publicación con la nueva configuración:** tras aprobar la PR, y **antes de fusionarla**, cambia **Settings → Pages → Build and deployment → Source** de **Deploy from a branch** a **GitHub Actions**. Esta opción es un ajuste del repositorio, no un archivo versionado. [Guía de GitHub](https://docs.github.com/es/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site). No fusiones con la configuración de publicación antigua.

La PR genera una vista previa descargable en Actions (`portfolio-y-cv`) pero no publica. Al fusionar en `main`, el flujo **Portfolio y CV** valida el contenido, genera y comprueba la web y el PDF de ese mismo commit y despliega un solo artefacto. Si falla la generación o una prueba, no se despliega y GitHub Pages conserva la publicación anterior. Los cambios posteriores solo requieren editar el JSON y fusionar en `main`. El flujo también se puede lanzar manualmente sobre `main` desde Actions.

Conservamos `/portfolio/123456/` como redirección al inicio, en lugar de mantener una segunda copia del contenido.

### Tiempo acumulado en Experiencia

En las entradas de Informática usa `"work_period": {"start": "AAAA-MM", "end": "AAAA-MM"}` en lugar de `date`. Incluye los puestos y prácticas que deben sumar; omite `end` si la etapa sigue activa. Para baloncesto, edita `coaching_period` en la sección Experiencia. Las mismas fechas generan los textos de trayectoria en la web y el PDF. Las barras solo aparecen en la web: su escala es compartida y se recalculan sin publicar de nuevo, sumando meses cerrados y sin duplicar solapamientos de un sector.
