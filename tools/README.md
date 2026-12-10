# tools/

Verificador automático del catálogo UFV (tarea 2.1 de `ufv-perfil-estudiante`).

`verificar_catalogo.py` reconstruye el inventario de asignaturas (F1), los
resultados de aprendizaje globales (F2) y las relaciones asignatura →
resultado (F3) a partir de las copias locales de texto ya extraído en
`docs/fuentes/texto/` (no descarga nada de red), y los compara contra
`seeds/catalogo_real/` si existe. Si falta algún fichero fuente, falla de
forma explícita en vez de omitir la comprobación en silencio.

Uso:

```
python tools/verificar_catalogo.py
```

Opciones: `--docs-dir`, `--seeds-dir`, `--out`. Referencia de los datos
esperados: `.kiro/specs/ufv-perfil-estudiante/design.md`, Anexo A.

Pruebas (con fixtures sintéticas propias, no las fuentes reales):

```
cd backend
.venv/Scripts/python.exe -m pytest tests/test_tools_verificador_catalogo.py
```

Limitación conocida: el extractor de texto propio (`docs/fuentes/extract_pdf_text.py`)
rompe ocasionalmente una palabra entre dos líneas sin guion visible (p. ej.
"téc" + "nicas" en el resultado HAB1 de F2), lo que puede hacer que alguna
relación documentada no se reconstruya automáticamente. No se corrige con
heurísticas porque distinguirlo de un salto de línea normal no es fiable sin
inventar datos; queda para revisión manual cuando se carguen los seeds
(tareas 2.2 en adelante).
