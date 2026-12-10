# Fuentes oficiales UFV (F1-F4) - copias locales verificables

Copias locales descargadas de las URLs oficiales de la UFV, usadas por el
verificador automatico del catalogo (tarea 2.1) para no depender de
acceso de red en cada ejecucion. Descargadas el 2025 (ver fecha de los
ficheros). Metodo de extraccion: script propio en `extract_pdf_text.py`
(libreria estandar de Python, sin dependencias externas), igual que el
usado durante la fase de diseno para construir el Anexo A de design.md.

## Contenido

- `pdf/F1_plan_2025_2026.pdf`: Plan de estudios UFV 2025-2026 (grupo GIA3).
  https://cdn-omnicanal-prod.ufv.es/PLANES_DE_ESTUDIOS_PARA_MATRICULA_CURSO_2526_48c720c79c.pdf
- `pdf/F2_resultados_aprendizaje.pdf`: Resultados de aprendizaje del grado
  (marzo de 2023). https://notas.ufv.es/documentos/resultados_aprendizaje_inteligencia.pdf
- `pdf/F3_gd_{codigo}.pdf`: 23 guias docentes de 1o y 2o curso (codigos
  8800-8809, 8820-8829, 8845-8847). Patron:
  https://notas.ufv.es/documentos/gd/{codigo}_p.pdf
- `texto/*.txt`: texto extraido de cada PDF con `extract_pdf_text.py`.

F4 (paginas del grado) no se descarga como PDF: es HTML publico, legible
directamente con herramientas web estandar.

## Limitacion conocida

La extraccion de texto es propia, no oficial. En 8822 y 8825 intercala una
cabecera de pagina dentro de una frase (ver Anexo A.3 de design.md,
`revision_manual=1`). El 3o curso no tiene guia docente disponible con el
patron F3; se atribuye por la maquetacion de F1.
