from rest_framework import status

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema

from AppCore.basics.pagination.pagination import PaginacaoCustomizada
from AppCore.basics.views.basic_views import (
    BasicGetAPIView,
    BasicPatchAPIView,
    BasicPostAPIView,
    BasicRetrieveAPIView,
)

from Infraestrutura.permissoes.access import PodeAutorizarInfraestruturaMixin
from Infraestrutura.recursos.choices import TipoRecurso

from .models import Autorizacao
from .serializers import (
    AtualizarAutorizacaoSerializer,
    AutorizacaoSerializer,
    ConcederAutorizacaoSerializer,
    ListarAutorizacoesFiltrosSerializer,
    SerializerVazio,
)


@extend_schema(
    tags=['Infraestrutura · Autorizações'],
    summary='Listar autorizações',
    description='''
    Retorna autorizações de retirada por sala ou recurso.

    Os query params apenas reduzem o conjunto de resultados e nunca expandem
    o acesso além do permitido pela capacidade do usuário autenticado.

    **Permissões:** Capacidade `autorizar` em Infraestrutura.
    ''',
    parameters=[
        OpenApiParameter('beneficiario_id', OpenApiTypes.INT, OpenApiParameter.QUERY, required=False),
        OpenApiParameter('sala_id', OpenApiTypes.INT, OpenApiParameter.QUERY, required=False),
        OpenApiParameter('recurso_id', OpenApiTypes.INT, OpenApiParameter.QUERY, required=False),
        OpenApiParameter('vigente', OpenApiTypes.BOOL, OpenApiParameter.QUERY, required=False),
        OpenApiParameter(
            'tipo_recurso',
            OpenApiTypes.STR,
            OpenApiParameter.QUERY,
            required=False,
            enum=list(TipoRecurso.values),
        ),
        OpenApiParameter('busca', OpenApiTypes.STR, OpenApiParameter.QUERY, required=False),
        OpenApiParameter(
            'ordenacao',
            OpenApiTypes.STR,
            OpenApiParameter.QUERY,
            required=False,
            enum=list(ListarAutorizacoesFiltrosSerializer.ORDENACOES),
        ),
        OpenApiParameter('paginacao', OpenApiTypes.INT, OpenApiParameter.QUERY, required=False),
    ],
    responses={
        status.HTTP_200_OK: AutorizacaoSerializer(many=True),
        status.HTTP_401_UNAUTHORIZED: {'description': 'Não autenticado.'},
        status.HTTP_403_FORBIDDEN: {'description': 'Sem capacidade para autorizar infraestrutura.'},
    },
)
class ListarAutorizacoesView(PodeAutorizarInfraestruturaMixin, BasicGetAPIView):
    """GET /cortex/infraestrutura/autorizacoes/"""
    pagination_class = PaginacaoCustomizada
    serializer_class = AutorizacaoSerializer
    mensagem_sucesso = 'Autorizações listadas com sucesso.'

    def get_queryset(self):
        parametros = {
            campo: self.request.query_params.get(campo)
            for campo in ListarAutorizacoesFiltrosSerializer().fields
            if campo in self.request.query_params
        }
        filtros = ListarAutorizacoesFiltrosSerializer(data=parametros)
        filtros.is_valid(raise_exception=True)
        return Autorizacao().business.listar_para_filtros(**filtros.validated_data)


@extend_schema(
    tags=['Infraestrutura · Autorizações'],
    summary='Conceder autorização',
    description='''
    Concede autorização temporária ou permanente para sala ou recurso (XOR).

    **Permissões:** Capacidade `autorizar` em Infraestrutura.
    ''',
    request=ConcederAutorizacaoSerializer,
    responses={
        status.HTTP_201_CREATED: AutorizacaoSerializer,
        status.HTTP_400_BAD_REQUEST: {'description': 'Dados ou regras da autorização inválidos.'},
        status.HTTP_401_UNAUTHORIZED: {'description': 'Não autenticado.'},
        status.HTTP_403_FORBIDDEN: {'description': 'Sem capacidade para autorizar infraestrutura.'},
    },
)
class ConcederAutorizacaoView(PodeAutorizarInfraestruturaMixin, BasicPostAPIView):
    """POST /cortex/infraestrutura/autorizacoes/"""
    serializer_class = ConcederAutorizacaoSerializer
    mensagem_sucesso = 'Autorização concedida com sucesso.'

    def do_action_post(self, serializer_data, request, *args, **kwargs):
        autorizacao = Autorizacao().business.conceder_autorizacao(
            concedente=request.user,
            **serializer_data,
        )
        autorizacao = Autorizacao().business.obter_detalhado(autorizacao.pk)
        return {
            'mensagem': self.mensagem_sucesso,
            'dados': AutorizacaoSerializer(autorizacao).data,
            'status_code': status.HTTP_201_CREATED,
        }


@extend_schema(
    tags=['Infraestrutura · Autorizações'],
    summary='Detalhe da autorização',
    description='Retorna os dados de uma autorização.\n\n**Permissões:** Capacidade `autorizar` em Infraestrutura.',
    responses={
        status.HTTP_200_OK: AutorizacaoSerializer,
        status.HTTP_401_UNAUTHORIZED: {'description': 'Não autenticado.'},
        status.HTTP_403_FORBIDDEN: {'description': 'Sem capacidade para autorizar infraestrutura.'},
        status.HTTP_404_NOT_FOUND: {'description': 'Autorização não encontrada.'},
    },
)
class DetalheAutorizacaoView(PodeAutorizarInfraestruturaMixin, BasicRetrieveAPIView):
    """GET /cortex/infraestrutura/autorizacoes/<pk>/"""
    serializer_class = AutorizacaoSerializer
    mensagem_sucesso = 'Autorização obtida com sucesso.'

    def get_queryset(self):
        return Autorizacao().business.queryset_detalhado()


@extend_schema(
    tags=['Infraestrutura · Autorizações'],
    summary='Atualizar autorização',
    description='''
    Atualiza parcialmente alvo (`sala_id` ou `recurso_id`, mantendo XOR), período ou observação.

    **Permissões:** Capacidade `autorizar` em Infraestrutura.
    ''',
    request=AtualizarAutorizacaoSerializer,
    responses={
        status.HTTP_200_OK: AutorizacaoSerializer,
        status.HTTP_400_BAD_REQUEST: {'description': 'Atualização viola uma regra da autorização.'},
        status.HTTP_401_UNAUTHORIZED: {'description': 'Não autenticado.'},
        status.HTTP_403_FORBIDDEN: {'description': 'Sem capacidade para autorizar infraestrutura.'},
        status.HTTP_404_NOT_FOUND: {'description': 'Autorização não encontrada.'},
    },
)
class AtualizarAutorizacaoView(PodeAutorizarInfraestruturaMixin, BasicPatchAPIView):
    """PATCH /cortex/infraestrutura/autorizacoes/<pk>/"""
    serializer_class = AtualizarAutorizacaoSerializer
    mensagem_sucesso = 'Autorização atualizada com sucesso.'

    def get_queryset(self):
        return Autorizacao().business.queryset_detalhado()

    def do_action_patch(self, serializer_data, request, *args, **kwargs):
        autorizacao = self.object.business.atualizar_autorizacao(
            editor=request.user,
            **serializer_data,
        )
        autorizacao = Autorizacao().business.obter_detalhado(autorizacao.pk)
        return {
            'mensagem': self.mensagem_sucesso,
            'dados': AutorizacaoSerializer(autorizacao).data,
        }


@extend_schema(
    tags=['Infraestrutura · Autorizações'],
    summary='Revogar autorização',
    description='Revoga uma autorização vigente.\n\n**Permissões:** Capacidade `autorizar` em Infraestrutura.',
    request=None,
    responses={
        status.HTTP_200_OK: AutorizacaoSerializer,
        status.HTTP_400_BAD_REQUEST: {'description': 'Autorização não pode ser revogada.'},
        status.HTTP_401_UNAUTHORIZED: {'description': 'Não autenticado.'},
        status.HTTP_403_FORBIDDEN: {'description': 'Sem capacidade para autorizar infraestrutura.'},
        status.HTTP_404_NOT_FOUND: {'description': 'Autorização não encontrada.'},
    },
)
class RevogarAutorizacaoView(PodeAutorizarInfraestruturaMixin, BasicPostAPIView):
    """POST /cortex/infraestrutura/autorizacoes/<pk>/revogar/"""
    serializer_class = SerializerVazio
    mensagem_sucesso = 'Autorização revogada com sucesso.'

    def get_queryset(self):
        return Autorizacao().business.queryset_detalhado()

    def do_action_post(self, serializer_data, request, *args, **kwargs):
        autorizacao = self.get_object()
        autorizacao.business.revogar(request.user)
        autorizacao = Autorizacao().business.obter_detalhado(autorizacao.pk)
        return {
            'mensagem': self.mensagem_sucesso,
            'dados': AutorizacaoSerializer(autorizacao).data,
        }


@extend_schema(
    tags=['Infraestrutura · Autorizações'],
    summary='Reativar autorização',
    description='''
    Reativa uma autorização previamente revogada.

    **Permissões:** Capacidade `autorizar` em Infraestrutura.
    ''',
    request=None,
    responses={
        status.HTTP_200_OK: AutorizacaoSerializer,
        status.HTTP_400_BAD_REQUEST: {'description': 'Autorização não pode ser reativada.'},
        status.HTTP_401_UNAUTHORIZED: {'description': 'Não autenticado.'},
        status.HTTP_403_FORBIDDEN: {'description': 'Sem capacidade para autorizar infraestrutura.'},
        status.HTTP_404_NOT_FOUND: {'description': 'Autorização não encontrada.'},
    },
)
class ReativarAutorizacaoView(PodeAutorizarInfraestruturaMixin, BasicPostAPIView):
    """POST /cortex/infraestrutura/autorizacoes/<pk>/reativar/"""
    serializer_class = SerializerVazio
    mensagem_sucesso = 'Autorização reativada com sucesso.'

    def get_queryset(self):
        return Autorizacao().business.queryset_detalhado()

    def do_action_post(self, serializer_data, request, *args, **kwargs):
        autorizacao = self.get_object()
        autorizacao.business.reativar(request.user)
        autorizacao = Autorizacao().business.obter_detalhado(autorizacao.pk)
        return {
            'mensagem': self.mensagem_sucesso,
            'dados': AutorizacaoSerializer(autorizacao).data,
        }
