#core/api.py
from django.apps import apps
from rest_framework import routers, serializers, viewsets

def build_serializer(model):
    Meta = type("Meta", (), {"model": model, "fields": "__all__"})
    return type(f"{model.__name__}Serializer", (serializers.ModelSerializer,), {"Meta": Meta})

def build_viewset(model):
    serializer = build_serializer(model)
    queryset = model.objects.all()
    attrs = {
        "queryset": queryset,
        "serializer_class": serializer,
    }
    return type(f"{model.__name__}ViewSet", (viewsets.ModelViewSet,), attrs)

def build_router(app_label: str):
    router = routers.DefaultRouter()
    app_config = apps.get_app_config(app_label)
    for model in app_config.get_models():
        # Exponemos aunque sean managed=False (ORM funciona igual)
        vs = build_viewset(model)
        router.register(model._meta.model_name, vs, basename=model._meta.model_name)
    return router
