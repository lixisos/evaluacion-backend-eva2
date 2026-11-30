import json
import boto3
from datetime import timedelta
from django.conf import settings
from django.contrib.auth.models import User
from django.utils import timezone
from django.db import transaction
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, AllowAny

from .models import Herramienta, Contratista, Prestamo, Mantenimiento
from .serializers import (
    HerramientaSerializer, ContratistaSerializer,
    PrestamoSerializer, MantenimientoSerializer
)


# === ENDPOINTS PÚBLICOS (CATÁLOGO Y REGISTRO DE CLIENTES) ===

@api_view(['GET'])
@permission_classes([AllowAny])
def catalogo_publico_view(request):
    """Endpoint público de solo lectura para mostrar herramientas a clientes."""
    herramientas = Herramienta.objects.exclude(estado='DADO_DE_BAJA').order_by('codigo_interno')
    serializer = HerramientaSerializer(herramientas, many=True)
    return Response(serializer.data)


@api_view(['POST'])
@permission_classes([AllowAny])
@transaction.atomic
def registro_cliente_view(request):
    """Registra un usuario cliente en Django y lo vincula a un perfil Contratista."""
    username = request.data.get('username', '').strip()
    password = request.data.get('password', '')
    email = request.data.get('email', '').strip()
    rut = request.data.get('rut', '').strip()
    nombre_empresa = request.data.get('nombre_empresa', '').strip()
    responsable_obra = request.data.get('responsable_obra', '').strip()
    telefono = request.data.get('telefono', '+56 9 0000 0000').strip()

    if not all([username, password, email, rut, nombre_empresa, responsable_obra]):
        return Response({'error': 'Todos los campos son obligatorios.'}, status=status.HTTP_400_BAD_REQUEST)

    if User.objects.filter(username=username).exists():
        return Response({'error': 'Ese nombre de usuario ya está registrado.'}, status=status.HTTP_400_BAD_REQUEST)

    if Contratista.objects.filter(rut=rut).exists():
        return Response({'error': 'Ya existe una empresa registrada con ese RUT.'}, status=status.HTTP_400_BAD_REQUEST)

    user = User.objects.create_user(
        username=username,
        email=email,
        password=password,
        first_name=responsable_obra.split(' ')[0],
        last_name=' '.join(responsable_obra.split(' ')[1:])
    )

    contratista = Contratista.objects.create(
        user=user,
        rut=rut,
        nombre_empresa=nombre_empresa,
        responsable_obra=responsable_obra,
        telefono=telefono,
        email=email
    )

    return Response({
        'mensaje': 'Cuenta creada exitosamente. Ya puedes iniciar sesión.',
        'username': user.username,
        'contratista_id': contratista.id
    }, status=status.HTTP_201_CREATED)


# === ENDPOINTS AUXILIARES PROTEGIDOS CON JWT ===

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def perfil_usuario_view(request):
    """Retorna la identidad y rol (Admin vs Cliente) del usuario autenticado con JWT."""
    contratista = getattr(request.user, 'contratista_perfil', None)
    return Response({
        'id': request.user.id,
        'username': request.user.username,
        'nombre_completo': request.user.get_full_name() or request.user.username,
        'email': request.user.email,
        'is_staff': request.user.is_staff or request.user.is_superuser,
        'contratista_id': contratista.id if contratista else None,
        'empresa': contratista.nombre_empresa if contratista else 'Administración BuildCorp',
        'rut': contratista.rut if contratista else '',
        'bloqueado_por_morosidad': contratista.bloqueado_por_morosidad if contratista else False,
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def exportar_respaldo_s3_view(request):
    """Genera reporte JSON del inventario, lo sube a S3 con SSE-S3 (AES256) y devuelve URL prefirmada."""
    if not getattr(settings, 'USE_S3', False):
        return Response(
            {'error': 'Amazon S3 no está habilitado en modo local (USE_S3=False en .env).'},
            status=status.HTTP_400_BAD_REQUEST
        )

    herramientas = HerramientaSerializer(Herramienta.objects.all(), many=True).data
    contenido = json.dumps({
        'generado_por': request.user.username,
        'fecha': timezone.now().isoformat(),
        'total_activos': len(herramientas),
        'activos': herramientas,
    }, ensure_ascii=False, indent=2)

    s3_client = boto3.client(
        's3',
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
        aws_session_token=settings.AWS_SESSION_TOKEN,
        region_name=settings.AWS_S3_REGION_NAME,
    )

    nombre_objeto = f"reportes_privados/inventario_{timezone.now().strftime('%Y%m%d_%H%M%S')}.json"
    s3_client.put_object(
        Bucket=settings.AWS_STORAGE_BUCKET_NAME,
        Key=nombre_objeto,
        Body=contenido.encode('utf-8'),
        ContentType='application/json',
        ServerSideEncryption='AES256'
    )

    url_prefirmada = s3_client.generate_presigned_url(
        'get_object',
        Params={'Bucket': settings.AWS_STORAGE_BUCKET_NAME, 'Key': nombre_objeto},
        ExpiresIn=900
    )

    return Response({
        'mensaje': 'Reporte almacenado en S3 con cifrado SSE-S3 (AES256).',
        'objeto_s3': nombre_objeto,
        'url_prefirmada': url_prefirmada
    })


# === ENDPOINTS API REST (DRF) PROTEGIDOS CON JWT ===

class HerramientaViewSet(viewsets.ModelViewSet):
    queryset = Herramienta.objects.all().order_by('codigo_interno')
    serializer_class = HerramientaSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['estado', 'categoria', 'bodega_obra']


class ContratistaViewSet(viewsets.ModelViewSet):
    queryset = Contratista.objects.all().order_by('nombre_empresa')
    serializer_class = ContratistaSerializer
    permission_classes = [IsAuthenticated]

    @action(detail=True, methods=['post'])
    def alternar_bloqueo(self, request, pk=None):
        contratista = self.get_object()
        contratista.bloqueado_por_morosidad = not contratista.bloqueado_por_morosidad
        contratista.save()
        return Response({
            'id': contratista.id,
            'bloqueado_por_morosidad': contratista.bloqueado_por_morosidad
        })


class PrestamoViewSet(viewsets.ModelViewSet):
    queryset = Prestamo.objects.all().order_by('-id')
    serializer_class = PrestamoSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        user = self.request.user
        if user.is_staff or user.is_superuser:
            return Prestamo.objects.all().order_by('-id')
        contratista = getattr(user, 'contratista_perfil', None)
        if contratista:
            return Prestamo.objects.filter(contratista=contratista).order_by('-id')
        return Prestamo.objects.none()

    @transaction.atomic
    def perform_create(self, serializer):
        prestamo = serializer.save()
        herramienta = prestamo.herramienta
        herramienta.estado = 'EN_USO'
        herramienta.bodega_obra = prestamo.obra_destino
        herramienta.save()

    @action(detail=False, methods=['post'])
    @transaction.atomic
    def checkout_carrito(self, request):
        """Permite a un cliente autenticado arrendar múltiples equipos desde su carrito."""
        contratista = getattr(request.user, 'contratista_perfil', None)
        if not contratista:
            return Response({'error': 'Tu usuario no tiene un perfil de empresa cliente asociado.'}, status=status.HTTP_400_BAD_REQUEST)

        if contratista.verificar_morosidad():
            return Response({'error': 'Tu empresa está bloqueada por morosidad. Regulariza tus pagos para arrendar.'}, status=status.HTTP_403_FORBIDDEN)

        items = request.data.get('items', [])
        obra_destino = request.data.get('obra_destino', 'Obra Principal Cliente').strip()
        firma_entrega = request.data.get('firma_digital_entrega', '')
        pagar_ahora = bool(request.data.get('pagar_ahora', False))

        if not items:
            return Response({'error': 'El carrito está vacío.'}, status=status.HTTP_400_BAD_REQUEST)

        creados = []
        hoy = timezone.now().date()

        for item in items:
            herramienta = Herramienta.objects.select_for_update().filter(id=item.get('herramienta_id')).first()
            if not herramienta or herramienta.estado != 'DISPONIBLE':
                return Response(
                    {'error': f"El equipo '{herramienta.nombre if herramienta else item.get('herramienta_id')}' ya no está disponible."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            dias = max(1, int(item.get('dias', 1)))
            monto = herramienta.tarifa_diaria * dias
            estado_contrato = 'ACTIVO' if firma_entrega else 'PENDIENTE'
            estado_pago = 'PAGADO' if pagar_ahora else 'PENDIENTE'

            p = Prestamo.objects.create(
                herramienta=herramienta,
                contratista=contratista,
                obra_destino=obra_destino,
                fecha_entrega=hoy,
                fecha_devolucion_esperada=hoy + timedelta(days=dias),
                dias_arriendo=dias,
                monto_total=monto,
                estado_pago=estado_pago,
                estado=estado_contrato,
                firma_digital_entrega=firma_entrega
            )
            herramienta.estado = 'EN_USO'
            herramienta.bodega_obra = obra_destino
            herramienta.save()
            creados.append(p.id)

        return Response({
            'mensaje': f'Se generaron {len(creados)} contrato(s) de arriendo exitosamente.',
            'contratos_ids': creados
        }, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['post'])
    def firmar_contrato(self, request, pk=None):
        """Permite al cliente o admin firmar un contrato pendiente."""
        prestamo = self.get_object()
        firma = request.data.get('firma_digital_entrega', '')
        if not firma:
            return Response({'error': 'Debes dibujar tu firma digital.'}, status=status.HTTP_400_BAD_REQUEST)
        prestamo.firma_digital_entrega = firma
        if prestamo.estado == 'PENDIENTE':
            prestamo.estado = 'ACTIVO'
        prestamo.save()
        return Response({'mensaje': 'Contrato firmado digitalmente y activado.'})

    @action(detail=True, methods=['post'])
    def confirmar_pago(self, request, pk=None):
        """Marca un contrato como PAGADO (desde el cliente o conciliado por el admin)."""
        prestamo = self.get_object()
        prestamo.estado_pago = 'PAGADO'
        prestamo.save()
        return Response({'mensaje': f'Pago confirmado para el Contrato #{prestamo.id}.'})

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def registrar_devolucion(self, request, pk=None):
        prestamo = self.get_object()
        if prestamo.estado == 'DEVUELTO':
            return Response({'error': 'Este préstamo ya fue devuelto anteriormente.'}, status=status.HTTP_400_BAD_REQUEST)

        firma_devolucion = request.data.get('firma_digital_devolucion')
        horas_usadas = int(request.data.get('horas_usadas_en_prestamo', 0))
        bodega_retorno = request.data.get('bodega_retorno', 'Bodega Central')

        if not firma_devolucion:
            return Response({'error': 'La firma digital del responsable es obligatoria para devolver.'}, status=status.HTTP_400_BAD_REQUEST)

        prestamo.firma_digital_devolucion = firma_devolucion
        prestamo.horas_usadas_en_prestamo = horas_usadas
        prestamo.fecha_devolucion_real = timezone.now().date()
        prestamo.estado = 'DEVUELTO'
        prestamo.save()

        herramienta = prestamo.herramienta
        herramienta.horas_uso_acumuladas += horas_usadas
        herramienta.bodega_obra = bodega_retorno

        if herramienta.requiere_mantenimiento():
            herramienta.estado = 'MANTENIMIENTO'
            Mantenimiento.objects.create(
                herramienta=herramienta,
                tipo='PREVENTIVO',
                tecnico_responsable='Taller Central BuildCorp',
                descripcion_trabajo=f'Mantenimiento preventivo automático por alcanzar {herramienta.horas_uso_acumuladas} hrs de uso.',
                estado='PROGRAMADO'
            )
        else:
            herramienta.estado = 'DISPONIBLE'
        herramienta.save()

        return Response({'mensaje': 'Devolución registrada con éxito.', 'nuevo_estado_herramienta': herramienta.estado})

    @action(detail=False, methods=['post'])
    def verificar_alertas_morosidad(self, request):
        hoy = timezone.now().date()
        vencidos = Prestamo.objects.filter(estado__in=['ACTIVO', 'PENDIENTE'], fecha_devolucion_esperada__lt=hoy)
        bloqueados = 0
        for p in vencidos:
            p.estado = 'ATRASADO'
            p.save()
            if not p.contratista.bloqueado_por_morosidad:
                p.contratista.bloqueado_por_morosidad = True
                p.contratista.save()
                bloqueados += 1
        return Response({
            'prestamos_en_mora': Prestamo.objects.filter(estado='ATRASADO').count(),
            'nuevos_contratistas_bloqueados': bloqueados
        })


class MantenimientoViewSet(viewsets.ModelViewSet):
    queryset = Mantenimiento.objects.all().order_by('-id')
    serializer_class = MantenimientoSerializer
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def perform_create(self, serializer):
        mant = serializer.save()
        if mant.estado != 'COMPLETADO':
            h = mant.herramienta
            h.estado = 'MANTENIMIENTO'
            h.save()

    @action(detail=True, methods=['post'])
    @transaction.atomic
    def completar(self, request, pk=None):
        mant = self.get_object()
        mant.estado = 'COMPLETADO'
        mant.save()

        h = mant.herramienta
        h.estado = 'DISPONIBLE'
        h.limite_horas_mantenimiento = h.horas_uso_acumuladas + 100
        h.save()
        return Response({'mensaje': 'Mantenimiento completado. Herramienta nuevamente DISPONIBLE.'})