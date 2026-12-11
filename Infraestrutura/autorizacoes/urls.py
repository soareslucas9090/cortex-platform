from django.urls import path

from AppCore.basics.views.basic_views import roteador_por_metodo

from .views import (
    AtualizarAutorizacaoView,
    ConcederAutorizacaoView,
    DetalheAutorizacaoView,
    ListarAutorizacoesView,
    ReativarAutorizacaoView,
    RevogarAutorizacaoView,
)

urlpatterns = [
    path(
        'autorizacoes/',
        roteador_por_metodo(GET=ListarAutorizacoesView, POST=ConcederAutorizacaoView),
        name='autorizacoes-list',
    ),
    path(
        'autorizacoes/<int:pk>/',
        roteador_por_metodo(GET=DetalheAutorizacaoView, PATCH=AtualizarAutorizacaoView),
        name='autorizacao-detail',
    ),
    path(
        'autorizacoes/<int:pk>/revogar/',
        RevogarAutorizacaoView.as_view(),
        name='autorizacao-revogar',
    ),
    path(
        'autorizacoes/<int:pk>/reativar/',
        ReativarAutorizacaoView.as_view(),
        name='autorizacao-reativar',
    ),
]
