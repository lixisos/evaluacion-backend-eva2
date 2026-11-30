from rest_framework import serializers
from .models import Herramienta, Contratista, Prestamo, Mantenimiento


class HerramientaSerializer(serializers.ModelSerializer):
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    alerta_mantenimiento = serializers.SerializerMethodField()

    class Meta:
        model = Herramienta
        fields = '__all__'

    def get_alerta_mantenimiento(self, obj):
        return obj.requiere_mantenimiento()


class ContratistaSerializer(serializers.ModelSerializer):
    total_contratos = serializers.IntegerField(source='prestamos.count', read_only=True)
    deuda_pendiente = serializers.SerializerMethodField()

    class Meta:
        model = Contratista
        fields = '__all__'

    def get_deuda_pendiente(self, obj):
        impagos = obj.prestamos.filter(estado_pago='PENDIENTE')
        return sum(float(p.monto_total) for p in impagos)


class PrestamoSerializer(serializers.ModelSerializer):
    herramienta_nombre = serializers.CharField(source='herramienta.nombre', read_only=True)
    herramienta_codigo = serializers.CharField(source='herramienta.codigo_interno', read_only=True)
    herramienta_categoria = serializers.CharField(source='herramienta.categoria', read_only=True)
    tarifa_diaria = serializers.DecimalField(source='herramienta.tarifa_diaria', max_digits=10, decimal_places=2, read_only=True)
    contratista_nombre = serializers.CharField(source='contratista.nombre_empresa', read_only=True)
    contratista_rut = serializers.CharField(source='contratista.rut', read_only=True)
    responsable_obra = serializers.CharField(source='contratista.responsable_obra', read_only=True)
    esta_atrasado = serializers.BooleanField(read_only=True)
    dias_atraso = serializers.IntegerField(read_only=True)
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    estado_pago_display = serializers.CharField(source='get_estado_pago_display', read_only=True)

    class Meta:
        model = Prestamo
        fields = '__all__'

    def validate(self, data):
        if self.instance is None:
            herramienta = data.get('herramienta')
            contratista = data.get('contratista')

            if contratista.verificar_morosidad():
                raise serializers.ValidationError(
                    f"ALERTA DE MOROSIDAD: El contratista '{contratista.nombre_empresa}' está BLOQUEADO por tener préstamos vencidos."
                )

            if herramienta.estado != 'DISPONIBLE':
                raise serializers.ValidationError(
                    f"La herramienta '{herramienta.nombre}' no está disponible (Estado actual: {herramienta.get_estado_display()})."
                )
        return data

    def create(self, validated_data):
        herramienta = validated_data['herramienta']
        dias = validated_data.get('dias_arriendo', 1) or 1
        if not validated_data.get('monto_total'):
            validated_data['monto_total'] = herramienta.tarifa_diaria * dias
        return super().create(validated_data)


class MantenimientoSerializer(serializers.ModelSerializer):
    herramienta_nombre = serializers.CharField(source='herramienta.nombre', read_only=True)
    herramienta_codigo = serializers.CharField(source='herramienta.codigo_interno', read_only=True)
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)

    class Meta:
        model = Mantenimiento
        fields = '__all__'