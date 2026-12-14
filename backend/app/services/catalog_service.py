"""Servicio de catalogo academico UFV (REQ-29, REQ-30): lectura y composicion de salidas."""

from __future__ import annotations

import sqlite3

from app.core.errors import no_encontrado
from app.repositories import catalogo_repo
from app.schemas.catalog import (
    AsignaturaOut,
    AsignaturaResumenOut,
    AsignaturasPageOut,
    EstadoCamposAsignaturaOut,
    GradoOut,
    RelacionAsignaturaResultadoOut,
    RelacionesPageOut,
    ResultadoGlobalOut,
    ResultadoPropioOut,
    ResultadoRelacionadoOut,
    ResultadosAprendizajeOut,
)
from app.schemas.common import FuenteOut

_CAMPOS_GRADO = (
    "nombre",
    "institucion",
    "ubicacion",
    "url_oficial",
    "ects_totales",
    "duracion_anios",
    "modalidad",
    "idioma",
)


def _fuente(fila: sqlite3.Row) -> FuenteOut:
    return FuenteOut(
        codigo_fuente=fila["fuente_codigo"],
        tipo=fila["fuente_tipo"],
        url=fila["fuente_url"],
        version_academica=fila["fuente_version_academica"],
        fecha_documento=fila["fuente_fecha_documento"],
        fecha_consulta=fila["fuente_fecha_consulta"],
        metodo_verificacion=fila["fuente_metodo_verificacion"],
    )


def get_degree(db: sqlite3.Connection) -> GradoOut:
    fila = catalogo_repo.get_degree(db)
    if fila is None:
        raise no_encontrado("El catalogo del grado no esta cargado")
    return GradoOut(
        id=fila["id"],
        nombre=fila["nombre"],
        institucion=fila["institucion"],
        ubicacion=fila["ubicacion"],
        url_oficial=fila["url_oficial"],
        ects_totales=fila["ects_totales"],
        duracion_anios=fila["duracion_anios"],
        modalidad=fila["modalidad"],
        idioma=fila["idioma"],
        estado_campos={
            campo: "verificado" if fila[campo] is not None else "pendiente_de_verificar"
            for campo in _CAMPOS_GRADO
        },
        fuente=_fuente(fila),
    )


def asignatura_out(fila: sqlite3.Row) -> AsignaturaOut:
    return AsignaturaOut(
        id=fila["id"],
        grado_id=fila["grado_id"],
        codigo=fila["codigo"],
        nombre=fila["nombre"],
        curso=fila["curso"],
        cuatrimestre=fila["cuatrimestre"],
        semestre_inicio=fila["semestre_inicio"],
        semestre_fin=fila["semestre_fin"],
        ects=fila["ects"],
        tipologia=fila["tipologia"],
        idioma=fila["idioma"],
        curso_atribucion=fila["curso_atribucion"],
        estado_campos=EstadoCamposAsignaturaOut(
            codigo=fila["codigo_estado"],
            curso=fila["curso_estado"],
            cuatrimestre=fila["cuatrimestre_estado"],
            ects=fila["ects_estado"],
            tipologia=fila["tipologia_estado"],
            idioma=fila["idioma_estado"],
        ),
        version_academica=fila["version_academica"],
        fuente=_fuente(fila),
    )


def list_subjects(
    db: sqlite3.Connection,
    *,
    grado_id: int | None,
    curso: int | None,
    cuatrimestre: str | None,
    semestre: int | None,
    tipologia: str | None,
    limit: int,
    offset: int,
) -> AsignaturasPageOut:
    filtros = dict(
        grado_id=grado_id,
        curso=curso,
        cuatrimestre=cuatrimestre,
        semestre=semestre,
        tipologia=tipologia,
    )
    filas = catalogo_repo.list_subjects(db, **filtros, limit=limit, offset=offset)
    return AsignaturasPageOut(
        items=[asignatura_out(f) for f in filas],
        total=catalogo_repo.count_subjects(db, **filtros),
        limit=limit,
        offset=offset,
    )


def _relacion_out(fila: sqlite3.Row) -> RelacionAsignaturaResultadoOut:
    if fila["resultado_codigo"] is not None:
        resultado = ResultadoRelacionadoOut(
            ambito="global",
            id=fila["resultado_global_id"],
            codigo=fila["resultado_codigo"],
            tipo=fila["resultado_tipo"],
            texto=fila["resultado_texto"],
            estado=fila["resultado_estado"],
        )
    else:
        resultado = ResultadoRelacionadoOut(
            ambito="asignatura",
            id=fila["resultado_propio_id"],
            codigo=None,
            tipo=None,
            texto=fila["resultado_propio_texto"],
        )
    return RelacionAsignaturaResultadoOut(
        id=fila["id"],
        asignatura=AsignaturaResumenOut(
            id=fila["asignatura_id"],
            codigo=fila["asignatura_codigo"],
            nombre=fila["asignatura_nombre"],
        ),
        resultado=resultado,
        origen=fila["origen"],
        metodo_vinculo=fila["metodo_vinculo"],
        revision_manual=bool(fila["revision_manual"]),
        fuente=_fuente(fila) if fila["fuente_codigo"] is not None else None,
    )


def get_learning_outcomes(
    db: sqlite3.Connection,
    *,
    asignatura_id: int | None,
    asignatura_codigo: str | None,
    origen: str | None,
    limit: int,
    offset: int,
) -> ResultadosAprendizajeOut:
    """Resultados globales (siempre completos) y relaciones asignatura-resultado.

    COMP1 se devuelve con ``estado='pendiente_de_verificar'`` y sin texto
    mientras no se localice en F2 (REQ-29 AC8). Una relacion ``documentada``
    siempre lleva su fuente (guia docente) y el metodo de vinculo; para
    asignaturas sin guia (3o, 4o, optativas) no existe ninguna (RN-25).
    """
    globales = [
        ResultadoGlobalOut(
            id=f["id"],
            codigo=f["codigo"],
            tipo=f["tipo"],
            texto=f["texto"],
            estado=f["estado"],
            fecha_documento=f["fecha_documento"],
            fuente=_fuente(f),
        )
        for f in catalogo_repo.list_global_outcomes(db)
    ]
    filtros = dict(asignatura_id=asignatura_id, asignatura_codigo=asignatura_codigo, origen=origen)
    filas = catalogo_repo.list_relations(db, **filtros, limit=limit, offset=offset)
    propios = [
        ResultadoPropioOut(
            id=f["id"],
            asignatura=AsignaturaResumenOut(
                id=f["asignatura_id"], codigo=f["asignatura_codigo"], nombre=f["asignatura_nombre"]
            ),
            texto=f["texto"],
            orden=f["orden"],
            revision_manual=bool(f["revision_manual"]),
            fuente=_fuente(f) if f["fuente_codigo"] is not None else None,
        )
        for f in catalogo_repo.list_own_outcomes(db, asignatura_id, asignatura_codigo)
    ]
    return ResultadosAprendizajeOut(
        resultados_globales=globales,
        resultados_propios=propios,
        relaciones=RelacionesPageOut(
            items=[_relacion_out(f) for f in filas],
            total=catalogo_repo.count_relations(db, **filtros),
            limit=limit,
            offset=offset,
        ),
    )
