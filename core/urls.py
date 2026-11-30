from django.contrib import admin
from django.http import JsonResponse, HttpResponse
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from app.views import (
    HerramientaViewSet, ContratistaViewSet,
    PrestamoViewSet, MantenimientoViewSet,
    perfil_usuario_view, exportar_respaldo_s3_view,
    catalogo_publico_view, registro_cliente_view
)

router = DefaultRouter()
router.register(r'herramientas', HerramientaViewSet, basename='herramientas')
router.register(r'contratistas', ContratistaViewSet, basename='contratistas')
router.register(r'prestamos', PrestamoViewSet, basename='prestamos')
router.register(r'mantenimientos', MantenimientoViewSet, basename='mantenimientos')


def api_root_status(request):
    return JsonResponse({
        'sistema': 'BuildCorp API RESTful (EVA 4)',
        'estado': 'Operativo',
        'documentacion_swagger': '/api/docs/',
        'catalogo_publico': '/api/catalogo-publico/'
    })


def favicon_empty(request):
    return HttpResponse(status=204)


def custom_404_handler(request, exception=None):
    return JsonResponse({
        'estado': 'ruta_no_encontrada',
        'mensaje': 'El recurso solicitado no existe en la API de BuildCorp.',
        'inicio': '/',
        'documentacion': '/api/docs/'
    }, status=404)


def custom_500_handler(request):
    return JsonResponse({
        'estado': 'error_controlado',
        'mensaje': 'Ocurrió un incidente interno controlado. Intenta nuevamente.'
    }, status=500)


urlpatterns = [
    path('', api_root_status, name='api_root'),
    path('favicon.ico', favicon_empty, name='favicon'),
    path('admin/', admin.site.urls),
    path('api/catalogo-publico/', catalogo_publico_view, name='api_catalogo_publico'),
    path('api/registro-cliente/', registro_cliente_view, name='api_registro_cliente'),
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/perfil/', perfil_usuario_view, name='api_perfil'),
    path('api/respaldo-s3/', exportar_respaldo_s3_view, name='api_respaldo_s3'),
    path('api/', include(router.urls)),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]

handler404 = custom_404_handler
handler500 = custom_500_handler