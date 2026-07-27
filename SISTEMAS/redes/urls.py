# redes/urls.py
from django.urls import path
from . import views

app_name = "redes"

urlpatterns = [
    path("", views.panel, name="panel"),
    path("topologia/", views.topologia, name="topologia"),

    # ISPs
    path("isps/", views.isp_list, name="isp_list"),
    path("isps/crear/", views.isp_create, name="isp_create"),
    path("isps/<int:pk>/editar/", views.isp_update, name="isp_update"),
    path("isps/<int:pk>/eliminar/", views.isp_delete, name="isp_delete"),

    # IPs públicas
    path("ips-publicas/", views.ippublica_list, name="ippublica_list"),
    path("ips-publicas/crear/", views.ippublica_create, name="ippublica_create"),
    path("ips-publicas/<int:pk>/editar/", views.ippublica_update, name="ippublica_update"),
    path("ips-publicas/<int:pk>/eliminar/", views.ippublica_delete, name="ippublica_delete"),

    # Redes LAN
    path("redes/", views.red_list, name="red_list"),
    path("redes/crear/", views.red_create, name="red_create"),
    path("redes/<int:pk>/editar/", views.red_update, name="red_update"),
    path("redes/<int:pk>/eliminar/", views.red_delete, name="red_delete"),

    # VLANs
    path("vlans/", views.vlan_list, name="vlan_list"),
    path("vlans/crear/", views.vlan_create, name="vlan_create"),
    path("vlans/<int:pk>/editar/", views.vlan_update, name="vlan_update"),
    path("vlans/<int:pk>/eliminar/", views.vlan_delete, name="vlan_delete"),

    # IPs de dispositivos
    path("ips-dispositivo/", views.ipdispositivo_list, name="ipdispositivo_list"),
    path("ips-dispositivo/crear/", views.ipdispositivo_create, name="ipdispositivo_create"),
    path("ips-dispositivo/<int:pk>/editar/", views.ipdispositivo_update, name="ipdispositivo_update"),
    path("ips-dispositivo/<int:pk>/eliminar/", views.ipdispositivo_delete, name="ipdispositivo_delete"),
]
