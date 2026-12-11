from django.core.exceptions import ObjectDoesNotExist

from drf_spectacular.utils import extend_schema_field, extend_schema_serializer
from rest_framework import serializers

from Infraestrutura.recursos.choices import TipoRecurso

from .models import Autorizacao


@extend_schema_serializer(component_name='AutorizacaoUsuarioResumo')
class UsuarioResumoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField()
    cpf = serializers.CharField()


@extend_schema_serializer(component_name='AutorizacaoSalaResumo')
class SalaResumoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField()


@extend_schema_serializer(component_name='AutorizacaoRecursoResumo')
class RecursoResumoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    codigo = serializers.CharField()
    tipo = serializers.CharField()
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)
    descricao = serializers.CharField()
    sala = SalaResumoSerializer(read_only=True)


@extend_schema_serializer(component_name='AutorizacaoCursoResumo')
class CursoResumoSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    nome = serializers.CharField()


class AutorizacaoSerializer(serializers.ModelSerializer):
    beneficiario = UsuarioResumoSerializer(read_only=True)
    concedente = UsuarioResumoSerializer(read_only=True)
    revogador = UsuarioResumoSerializer(read_only=True)
    sala = SalaResumoSerializer(read_only=True)
    recurso = RecursoResumoSerializer(read_only=True)
    vigente = serializers.BooleanField(read_only=True)
    cursos = serializers.SerializerMethodField()

    @extend_schema_field(CursoResumoSerializer(many=True))
    def get_cursos(self, obj):
        try:
            aluno = obj.beneficiario.aluno
        except ObjectDoesNotExist:
            return []
        vinculos = getattr(aluno, 'cursos_ativos_autorizacao', [])
        return CursoResumoSerializer([vinculo.curso for vinculo in vinculos], many=True).data

    class Meta:
        model = Autorizacao
        fields = [
            'id',
            'beneficiario',
            'cursos',
            'concedente',
            'sala',
            'recurso',
            'data_inicio',
            'data_fim',
            'revogado_em',
            'revogador',
            'observacao',
            'vigente',
            'created_at',
        ]


class ConcederAutorizacaoSerializer(serializers.Serializer):
    beneficiario_id = serializers.IntegerField()
    sala_id = serializers.IntegerField(required=False, allow_null=True)
    recurso_id = serializers.IntegerField(required=False, allow_null=True)
    data_inicio = serializers.DateField()
    data_fim = serializers.DateField(required=False, allow_null=True)
    observacao = serializers.CharField(required=False, allow_blank=True, default='')


class AtualizarAutorizacaoSerializer(serializers.Serializer):
    sala_id = serializers.IntegerField(required=False, allow_null=True)
    recurso_id = serializers.IntegerField(required=False, allow_null=True)
    data_inicio = serializers.DateField(required=False)
    data_fim = serializers.DateField(required=False, allow_null=True)
    observacao = serializers.CharField(required=False, allow_blank=True)


class SerializerVazio(serializers.Serializer):
    pass


class ListarAutorizacoesFiltrosSerializer(serializers.Serializer):
    CAMPOS_ORDENACAO = ('sala', 'beneficiario', 'curso', 'recurso', 'data_fim')
    ORDENACOES = CAMPOS_ORDENACAO + tuple(f'-{campo}' for campo in CAMPOS_ORDENACAO)

    beneficiario_id = serializers.CharField(required=False, allow_blank=True)
    sala_id = serializers.CharField(required=False, allow_blank=True)
    recurso_id = serializers.CharField(required=False, allow_blank=True)
    vigente = serializers.CharField(required=False, allow_blank=True)
    tipo_recurso = serializers.CharField(required=False, allow_blank=True, trim_whitespace=True)
    busca = serializers.CharField(required=False, allow_blank=True, trim_whitespace=True)
    ordenacao = serializers.CharField(required=False, allow_blank=True, trim_whitespace=True)

    def validate_ordenacao(self, value):
        if value in self.ORDENACOES:
            return value
        return None

    def validate_tipo_recurso(self, value):
        if value in TipoRecurso.values:
            return value
        return None

    def validate(self, attrs):
        for campo in ('beneficiario_id', 'sala_id', 'recurso_id'):
            if campo in attrs:
                valor = attrs[campo]
                attrs[campo] = int(valor) if valor.isdecimal() and int(valor) > 0 else None
        if 'vigente' in attrs:
            valor = attrs['vigente'].lower()
            attrs['vigente'] = valor == 'true' if valor in ('true', 'false') else None
        return attrs
