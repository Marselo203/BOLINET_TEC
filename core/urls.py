#core/urls.py
from django.contrib import admin
from django.urls import path, include
from core.api import build_router
from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from pages import views as pages_views  # usarás pages/views.py
from django.conf import settings
from django.conf.urls.static import static
from core.views import cambiar_contrasena_forzado

handler403 = "pages.views.permission_denied"
api_router = build_router("sims")

urlpatterns = [
     # Auth
    path("accounts/login/",  auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("accounts/password_change/", auth_views.PasswordChangeView.as_view(template_name="registration/password_change_form.html", success_url="/accounts/password_change/done/"), name="password_change"),
    path("accounts/password_change/done/", auth_views.PasswordChangeDoneView.as_view(template_name="registration/password_change_done.html"), name="password_change_done"),
    path("accounts/cambiar-password-forzado/", cambiar_contrasena_forzado, name="cambiar_contrasena_forzado"),

    # Dashboard & Hub
    path("", pages_views.module_hub, name="module_hub"),
    path("hub/", pages_views.module_hub, name="module_hub_old"),
    path("sistemas/", pages_views.dashboard, name="dashboard"),
    path("", include("django.contrib.auth.urls")),

    # Apps
    path("sims/", include("sims.urls")),            # ya lo tienes
    path("mantenimiento/", include("mantenimiento.urls")),  # si aplica
    path("admin/", admin.site.urls),
    # Submódulos SISTEMAS — deben ir ANTES del include de 'pages' (que captura /inventario/ en su raíz)
    path("inventario/", include("inventario.urls")),
    path("redes/", include("redes.urls")),
    path("", include("pages.urls")),  # Esto incluye las URLs de la app 'pages'
    path("reportes/sims/", include("sims.urls")),  # Aquí se incluyen las rutas de 'sims'
    path("api/", include(api_router.urls)),
    path("mantenimiento/", include("mantenimiento.urls")),

    #path("mantenimientos/",include("manteniemiento.urls")),
    path("tecnica/", include("tecnica.urls")),
    path("monitor/", include("Monitores.urls")),
    path("impresoras/", include("impresoras.urls")),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

