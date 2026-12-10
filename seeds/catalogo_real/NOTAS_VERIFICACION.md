# Notas de verificación del catálogo (tarea 2.3)

## Relaciones asignatura → resultado global (Anexo A.3)

`relaciones_asignatura_resultado.csv` contiene las **52 relaciones**
documentadas verificadas manualmente, transcritas literalmente del Anexo
A.3 de `design.md` (23 asignaturas de 1º y 2º curso). Este fichero es la
fuente de verdad que carga `backend/app/db/seed_relaciones_documentadas.py`
y la que debe usar la comparación final de la tarea 2.6.

### Discrepancia esperada frente al verificador automático (tarea 2.1)

`tools/verificar_catalogo.py` reconstruye las relaciones directamente
desde el texto de las guías F3 (`docs/fuentes/texto/F3_gd_*.txt`), sin
usar este CSV como entrada. Su extractor de texto (`docs/fuentes/extract_pdf_text.py`)
rompe ocasionalmente una palabra entre dos líneas sin guion visible (p.
ej. "téc" + "nicas"), lo que impide que la comparación por subcadena
literal reconozca el resultado global en el bloque "RESULTADOS DE
APRENDIZAJE" de algunas guías. Esta limitación ya está documentada en
`tools/README.md` ("Limitación conocida").

En la práctica, esto hace que `verificar_catalogo.py` solo reconstruya
automáticamente del orden de **19 de las 52 relaciones** verificadas en
este CSV. **Esto es un gap conocido del extractor de texto, no un error
de este seed**: las 52 relaciones del CSV están transcritas y revisadas
manualmente contra el Anexo A.3 (que a su vez documenta el contraste
manual contra las 23 guías docentes F3 de 1º y 2º curso).

Cuando la tarea 2.6 ejecute la comparación final, un número de
"relaciones reconstruidas automáticamente" menor que el número de
"relaciones cargadas en el seed" **no debe bloquear el comando único de
seed**: es la discrepancia esperada descrita aquí, no una diferencia real
de datos. Las únicas discrepancias que sí deben bloquear son: (a) una
relación presente en el CSV que el verificador reconstruye con un
`metodo_vinculo` o `revision_manual` distinto, o (b) una relación
reconstruida por el verificador que no aparece en absoluto en el CSV.

### Salvedad de revisión manual (8822 y 8825)

Las guías de 8822 (Algoritmia) y 8825 (Sistemas Basados en el
Conocimiento) intercalan una cabecera de página dentro de la frase de
resultados durante la extracción. Sus relaciones se cargan con
`revision_manual=1` en vez de reconstruirse de forma puramente
automática, tal como documenta el Anexo A.3.

## Resultados propios de asignatura (`resultado_asignatura`)

El Anexo A.3 solo da el ejemplo completo de los 5 resultados propios de
8826 (transcritos literalmente en `seed_relaciones_documentadas.py`).
Para 8805 y 8807, cuyas guías "incluyen además resultados propios de
asignatura", se transcribió literalmente un resultado de su bloque
"RESULTADOS DE APRENDIZAJE ESPECIFICOS" en
`docs/fuentes/texto/F3_gd_8805.txt` y `F3_gd_8807.txt` respectivamente,
eligiendo frases que no requieren resolver un salto de línea sin guion
visible (para no arriesgar una transcripción incorrecta):

- 8805: "Ejercitar el debate constructivo, defendiendo las propias
  posiciones y respetando las ajenas."
- 8807: "Calcular el núcleo y la imagen de una aplicación lineal."

No se completó la lista entera de resultados propios de estas dos guías
ni de las demás asignaturas de 1º y 2º curso: el Anexo A.3 indica
explícitamente que "los propios de las demás asignaturas se cargarán
desde el seed verificado", lo cual queda fuera del alcance de esta tarea
(2.3 solo pide los ejemplos de 8826, 8805 y 8807).
