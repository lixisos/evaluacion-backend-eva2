from datetime import timedelta
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from django.utils import timezone
from app.models import Herramienta, Contratista, Prestamo, Mantenimiento

FIRMA_DEMO = (
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAALQAAAAyCAYAAAD1JPH3AAACEklEQVR4nO2cyxGCQBAFxQyMwBzMPwZzMAJDwNNWUZT8Zue3U903D7ij2zwWGJjmeb4BVOEeXQCAJggNpUBoKAVCQykQGkqB0FAKhIZSIDSUAqGhFAgNpUgj9OP54h48dDNl6OVYy/z9vKeoWmBswhOaZAZNQoXekhnJQUp4Qi9hqQG9hAl9tG4mpUFCiNB7snqndKuFHagG7kL/E2dLYmvJ1jIj9fi4Cn1WZo+U3jshRexxcRP6SjIfbWdRi8e4YI+L0BKZPdfS3897+jde5rTOWlc05ncKpcm83lZLcOnVlSyXFM+KnKVeb9yFvvpHt+01JkjjhDRCFIs0riq8qdAaPRpaKS05UkRLrXV0u8rIspsJ3TMZW9/Vu720Fs3fIhlLe7zexM8svInQ2gL0pLRWLdaiee40klrOEi27utBWEyNNac3WVG2po5c0ErKnu6rQlikjSWmrPuteETOlsTZHwg8jtMckXUlp64cGrko9Yhpr83i+5iGE9kqcsymd6SSuchpnxERoywk7SukIgbjZkYduob2fB9xL6eg0jB4fOns5IvoJMiXz3nhb/SFgi1joDAJlelBgOS4ixyEWej1p3t1xy8+8BgEaXUuOJk6kQLRRwpIUL5qRkmHZA7lI9RqDXpAZhk7ohscdKBiDEkIDNEotOQAQGkqB0FAKhIZSIDSUAqGhFAgNpUBoKAVCQyl+7rabGTZRYxIAAAAASUVORK5CYII="
)


class Command(BaseCommand):
    help = 'Pobla la base de datos de BuildCorp con equipos, contratistas, contratos y mantenimientos iniciales.'

    def handle(self, *args, **kwargs):
        hoy = timezone.now().date()

        equipos = [
            ('EXC-320', 'Excavadora Hidráulica CAT 320', 'Maquinaria Pesada', 'Obra Costanera Norte', 'EN_USO', 120000, 45, 100),
            ('RET-416', 'Retroexcavadora CAT 416F2', 'Maquinaria Pesada', 'Bodega Central', 'DISPONIBLE', 95000, 20, 100),
            ('MIN-236', 'Minicargador Frontal Bobcat S570', 'Maquinaria Pesada', 'Bodega Central', 'DISPONIBLE', 75000, 15, 100),
            ('HOR-180', 'Hormigonera Industrial 180L', 'Construcción', 'Bodega Central', 'DISPONIBLE', 25000, 30, 100),
            ('COM-090', 'Placa Compactadora Reversible 90kg', 'Construcción', 'Edificio Los Andes', 'EN_USO', 32000, 60, 100),
            ('ROT-001', 'Rotomartillo Demoledor Bosch GSH 11', 'Herramientas Eléctricas', 'Bodega Central', 'DISPONIBLE', 18000, 12, 80),
            ('ESM-004', 'Esmeril Angular Industrial 9" DeWalt', 'Herramientas Eléctricas', 'Bodega Central', 'DISPONIBLE', 12000, 10, 80),
            ('GEN-050', 'Generador Eléctrico Insonorizado 50kVA', 'Equipos de Apoyo', 'Taller Central', 'MANTENIMIENTO', 65000, 105, 100),
        ]

        objs_equipos = {}
        for cod, nom, cat, bod, est, tar, hrs, lim in equipos:
            obj, _ = Herramienta.objects.get_or_create(
                codigo_interno=cod,
                defaults={
                    'nombre': nom,
                    'categoria': cat,
                    'bodega_obra': bod,
                    'estado': est,
                    'tarifa_diaria': tar,
                    'horas_uso_acumuladas': hrs,
                    'limite_horas_mantenimiento': lim,
                }
            )
            objs_equipos[cod] = obj

        # Cliente demo con acceso real al portal de cliente
        user_cliente, created = User.objects.get_or_create(
            username='carlos_ruiz',
            defaults={
                'email': 'carlos@constructoraandes.cl',
                'first_name': 'Carlos',
                'last_name': 'Ruiz',
            }
        )
        if created:
            user_cliente.set_password('BuildCorp2026!')
            user_cliente.save()

        c1, _ = Contratista.objects.get_or_create(
            rut='76.543.210-K',
            defaults={
                'user': user_cliente,
                'nombre_empresa': 'Constructora Los Andes SpA',
                'responsable_obra': 'Carlos Ruiz',
                'telefono': '+56 9 8765 4321',
                'email': 'carlos@constructoraandes.cl',
                'bloqueado_por_morosidad': False,
            }
        )

        c2, _ = Contratista.objects.get_or_create(
            rut='77.123.456-8',
            defaults={
                'nombre_empresa': 'Ingeniería y Obras Sur Ltda.',
                'responsable_obra': 'María Fernanda Soto',
                'telefono': '+56 9 7654 3210',
                'email': 'msoto@obrassur.cl',
                'bloqueado_por_morosidad': False,
            }
        )

        c3, _ = Contratista.objects.get_or_create(
            rut='76.998.877-5',
            defaults={
                'nombre_empresa': 'Movimiento de Tierras Araucanía',
                'responsable_obra': 'Jorge Valdés',
                'telefono': '+56 9 6543 2109',
                'email': 'jvaldes@mtaraucania.cl',
                'bloqueado_por_morosidad': True,
            }
        )

        # Contratos de ejemplo (1 pagado activo y 1 impago atrasado para alertas)
        if not Prestamo.objects.exists():
            Prestamo.objects.create(
                herramienta=objs_equipos['EXC-320'],
                contratista=c1,
                obra_destino='Obra Costanera Norte',
                fecha_entrega=hoy - timedelta(days=2),
                fecha_devolucion_esperada=hoy + timedelta(days=5),
                dias_arriendo=7,
                monto_total=840000,
                estado_pago='PAGADO',
                estado='ACTIVO',
                firma_digital_entrega=FIRMA_DEMO,
            )

            Prestamo.objects.create(
                herramienta=objs_equipos['COM-090'],
                contratista=c2,
                obra_destino='Edificio Los Andes - Piso 2',
                fecha_entrega=hoy - timedelta(days=6),
                fecha_devolucion_esperada=hoy - timedelta(days=1),
                dias_arriendo=5,
                monto_total=160000,
                estado_pago='PENDIENTE',
                estado='ATRASADO',
                firma_digital_entrega=FIRMA_DEMO,
            )

        Mantenimiento.objects.get_or_create(
            herramienta=objs_equipos['GEN-050'],
            estado='PROGRAMADO',
            defaults={
                'tipo': 'PREVENTIVO',
                'tecnico_responsable': 'Ing. Patricio Morales',
                'descripcion_trabajo': 'Cambio de filtros de aceite, revisión de alternador y carga de batería.',
                'costo': 45000,
            }
        )

        self.stdout.write(self.style.SUCCESS('✅ Datos iniciales de BuildCorp cargados correctamente.'))