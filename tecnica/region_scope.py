"""
Filtrado por región para el módulo técnica.

- Visión global: Administradores, Admin, Jefe de Técnica, Jefe_de_Sistemas,
  Sistemas y superusuarios.
- Acotados por UserProfile.region: Técnicos, Visualizadores.
"""
from __future__ import annotations

from django.http import Http404

FULL_SCOPE_GROUPS = frozenset(
    {'Administradores', 'Admin', 'Jefe de Técnica', 'Jefe_de_Sistemas', 'Sistemas'}
)
REGION_SCOPED_GROUPS = frozenset({'Técnicos', 'Visualizadores'})
TECNICO_WRITE_GROUPS = frozenset({'Técnicos'})


def user_has_full_tecnica_scope(user) -> bool:
    if not getattr(user, 'is_authenticated', False):
        return False
    if user.is_superuser:
        return True
    prof = getattr(user, 'profile', None)
    if prof and getattr(prof, 'vision_global_tecnica', False):
        return True
    return user.groups.filter(name__in=FULL_SCOPE_GROUPS).exists()


def user_is_region_scoped(user) -> bool:
    return (
        getattr(user, 'is_authenticated', False)
        and user.groups.filter(name__in=REGION_SCOPED_GROUPS).exists()
    )


def user_is_visualizador(user) -> bool:
    return (
        getattr(user, 'is_authenticated', False)
        and user.groups.filter(name='Visualizadores').exists()
    )


def user_is_tecnico_writer(user) -> bool:
    if not getattr(user, 'is_authenticated', False):
        return False
    if user.is_superuser or user.groups.filter(name='Jefe_de_Sistemas').exists():
        return True
    return user.groups.filter(name__in=TECNICO_WRITE_GROUPS).exists()


def can_view_tecnica_inventory(user) -> bool:
    """Inventario / detalle equipo / ubicaciones listado (lectura técnica + visualizadores)."""
    return user_has_full_tecnica_scope(user) or user_is_tecnico_writer(user) or user_is_visualizador(user)


def can_view_informes_turno(user) -> bool:
    return user_has_full_tecnica_scope(user) or user_is_region_scoped(user)


def can_edit_informes_turno(user) -> bool:
    return user_has_full_tecnica_scope(user) or user_is_tecnico_writer(user)


def get_profile_region_id(user):
    prof = getattr(user, 'profile', None)
    return getattr(prof, 'region_id', None) if prof else None


def filter_equipo_qs(qs, user):
    if user_has_full_tecnica_scope(user):
        return qs
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None:
            return qs.none()
        return qs.filter(region_id=rid)
    return qs


def filter_mantenimiento_qs(qs, user):
    if user_has_full_tecnica_scope(user):
        return qs
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None:
            return qs.none()
        return qs.filter(equipo__region_id=rid)
    return qs


def filter_informe_turno_qs(qs, user):
    if user_has_full_tecnica_scope(user):
        return qs
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None:
            return qs.none()
        return qs.filter(region_id=rid)
    return qs


def filter_ubicacion_qs(qs, user):
    if user_has_full_tecnica_scope(user):
        return qs
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None:
            return qs.none()
        return qs.filter(equipotecnica__region_id=rid).distinct()
    return qs


def filter_mantenimiento_tecnicos_qs(qs, user):
    if user_has_full_tecnica_scope(user):
        return qs
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None:
            return qs.none()
        return qs.filter(mantenimiento__equipo__region_id=rid)
    return qs


def filter_regiones_qs(qs, user):
    if user_has_full_tecnica_scope(user):
        return qs
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None:
            return qs.none()
        return qs.filter(region_id=rid)
    return qs


def filter_area_qs(qs, user):
    if user_has_full_tecnica_scope(user):
        return qs
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None:
            return qs.none()
        return qs.filter(region_id=rid)
    return qs


def filter_responsables_qs(qs, user):
    if user_has_full_tecnica_scope(user):
        return qs
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None:
            return qs.none()
        return qs.filter(region_id=rid)
    return qs


def ensure_equipo_visible(user, equipo) -> None:
    if user_has_full_tecnica_scope(user):
        return
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None or equipo.region_id != rid:
            raise Http404()
        return
    raise Http404()


def ensure_mantenimiento_visible(user, mant) -> None:
    if user_has_full_tecnica_scope(user):
        return
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None or mant.equipo.region_id != rid:
            raise Http404()
        return
    raise Http404()


def ensure_informe_turno_visible(user, informe) -> None:
    if user_has_full_tecnica_scope(user):
        return
    if user_is_region_scoped(user):
        rid = get_profile_region_id(user)
        if rid is None or informe.region_id != rid:
            raise Http404()
        return
    raise Http404()
