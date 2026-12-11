import logging

from django.db import transaction
from django.utils import timezone

from AppCore.core.business.business import ModelInstanceBusiness

logger = logging.getLogger(__name__)


class AutorizacaoBusiness(ModelInstanceBusiness):

    # TODO | 11/12/2026 - Não tem motivo para isso estar no business, isso não processa dados, apenas le
    def queryset_detalhado(self):
        """Retorna queryset com relacionamentos pré-carregados para exibição."""
        try:
            return self.object_instance.helper.queryset_detalhado()
        except Exception as e:
            self.relancar_ou_erro_sistema(e, 'Não foi possível consultar as autorizações.', logger)

    # TODO | 11/12/2026 - Não tem motivo para isso estar no business, isso não processa dados, apenas le
    def obter_detalhado(self, autorizacao_id: int):
        """Obtém uma autorização com relacionamentos pré-carregados."""
        try:
            return self.object_instance.helper.queryset_detalhado().get(pk=autorizacao_id)
        except Exception as e:
            self.relancar_ou_erro_sistema(e, 'Não foi possível consultar a autorização.', logger)

    # TODO | 11/12/2026 - Não tem motivo para isso estar no business, isso não processa dados, apenas le
    def listar_para_filtros(self, **filtros):
        """Lista autorizações aplicando filtros, busca e ordenação."""
        try:
            return self.object_instance.helper.listar_para_filtros(**filtros)
        except Exception as e:
            self.relancar_ou_erro_sistema(e, 'Não foi possível listar as autorizações.', logger)

    def conceder_autorizacao(
        self,
        beneficiario_id: int,
        concedente,
        sala_id=None,
        recurso_id=None,
        data_inicio=None,
        data_fim=None,
        observacao: str = '',
        **kwargs,
    ):
        """Concede autorização temporária ou permanente para sala ou recurso."""
        try:
            from .models import Autorizacao
            # TODO | 11/12/2026 - Aqui tá duplicando transaction. Business que é chamado apenas em views normais já são gerenciados por transaçÕes
            with transaction.atomic():
                self.object_instance.rules.pode_conceder(concedente)
                self.object_instance.rules.validar_alvo_xor(sala_id=sala_id, recurso_id=recurso_id)
                self.object_instance.rules.validar_vigencia(data_inicio, data_fim)
                self.object_instance.helper.travar_beneficiario(beneficiario_id)
                self.object_instance.rules.validar_beneficiario(self.object_instance.helper.buscar_beneficiario(beneficiario_id))
                self.object_instance.rules.validar_alvo_ativo(
                    sala=self.object_instance.helper.buscar_sala(sala_id) if sala_id is not None else None,
                    recurso=self.object_instance.helper.buscar_recurso(recurso_id) if recurso_id is not None else None,
                    sala_informada=sala_id is not None, recurso_informado=recurso_id is not None,
                )
                ha_sobreposicao = self.object_instance.helper.buscar_nao_revogadas_sobrepostas(
                    beneficiario_id=beneficiario_id,
                    data_inicio=data_inicio,
                    data_fim=data_fim,
                    sala_id=sala_id,
                    recurso_id=recurso_id,
                ).exists()
                self.object_instance.rules.validar_sem_sobreposicao(ha_sobreposicao)
                return Autorizacao.objects.create(
                    beneficiario_id=beneficiario_id,
                    concedente=concedente,
                    sala_id=sala_id,
                    recurso_id=recurso_id,
                    data_inicio=data_inicio,
                    data_fim=data_fim,
                    observacao=observacao,
                    **kwargs,
                )
        except Exception as e:
            self.relancar_ou_erro_sistema(e, 'Não foi possível conceder a autorização.', logger)

    def revogar(self, revogador):
        """Revoga a autorização registrando data e responsável."""
        try:
            # TODO | 11/12/2026 - Aqui tá duplicando transaction. Business que é chamado apenas em views normais já são gerenciados por transaçÕes
            with transaction.atomic():
                self.object_instance.rules.pode_revogar(revogador)
                self.object_instance.revogado_em = timezone.now()
                self.object_instance.revogador = revogador
                self.object_instance.save(update_fields=['revogado_em', 'revogador'])
        except Exception as e:
            self.relancar_ou_erro_sistema(e, 'Não foi possível revogar a autorização.', logger)

    def reativar(self, concedente):
        """Reativa autorização previamente revogada."""
        try:
            autorizacao = self.object_instance
            # TODO | 11/12/2026 - Aqui tá duplicando transaction. Business que é chamado apenas em views normais já são gerenciados por transaçÕes
            with transaction.atomic():
                self.object_instance.rules.pode_reativar(concedente)
                self.object_instance.helper.travar_beneficiario(autorizacao.beneficiario_id)
                self.object_instance.rules.validar_beneficiario(self.object_instance.helper.buscar_beneficiario(autorizacao.beneficiario_id))
                self.object_instance.rules.validar_alvo_ativo(
                    sala=self.object_instance.helper.buscar_sala(autorizacao.sala_id) if autorizacao.sala_id is not None else None,
                    recurso=self.object_instance.helper.buscar_recurso(autorizacao.recurso_id) if autorizacao.recurso_id is not None else None,
                    sala_informada=autorizacao.sala_id is not None, recurso_informado=autorizacao.recurso_id is not None,
                )
                ha_sobreposicao = self.object_instance.helper.buscar_nao_revogadas_sobrepostas(
                    beneficiario_id=autorizacao.beneficiario_id,
                    data_inicio=autorizacao.data_inicio,
                    data_fim=autorizacao.data_fim,
                    sala_id=autorizacao.sala_id,
                    recurso_id=autorizacao.recurso_id,
                    excluir_id=autorizacao.pk,
                ).exists()
                self.object_instance.rules.validar_sem_sobreposicao(ha_sobreposicao)
                self.object_instance.revogado_em = None
                self.object_instance.revogador = None
                self.object_instance.save(update_fields=['revogado_em', 'revogador'])
        except Exception as e:
            self.relancar_ou_erro_sistema(e, 'Não foi possível reativar a autorização.', logger)

    def atualizar_autorizacao(self, editor, **dados):
        """Atualiza alvo, período ou observação de uma autorização mantendo a regra XOR."""
        try:
            autorizacao = self.object_instance
            # TODO | 11/12/2026 - Aqui tá duplicando transaction. Business que é chamado apenas em views normais já são gerenciados por transaçÕes
            with transaction.atomic():
                autorizacao.rules.pode_editar(editor)

                sala_id = dados['sala_id'] if 'sala_id' in dados else autorizacao.sala_id
                recurso_id = dados['recurso_id'] if 'recurso_id' in dados else autorizacao.recurso_id
                data_inicio = dados['data_inicio'] if 'data_inicio' in dados else autorizacao.data_inicio
                data_fim = dados['data_fim'] if 'data_fim' in dados else autorizacao.data_fim
                observacao = dados['observacao'] if 'observacao' in dados else autorizacao.observacao

                autorizacao.rules.validar_alvo_xor(sala_id=sala_id, recurso_id=recurso_id)
                autorizacao.rules.validar_vigencia(data_inicio, data_fim)
                autorizacao.helper.travar_beneficiario(autorizacao.beneficiario_id)
                autorizacao.rules.validar_beneficiario(autorizacao.helper.buscar_beneficiario(autorizacao.beneficiario_id))
                autorizacao.rules.validar_alvo_ativo(
                    sala=autorizacao.helper.buscar_sala(sala_id) if sala_id is not None else None,
                    recurso=autorizacao.helper.buscar_recurso(recurso_id) if recurso_id is not None else None,
                    sala_informada=sala_id is not None, recurso_informado=recurso_id is not None,
                )
                ha_sobreposicao = autorizacao.helper.buscar_nao_revogadas_sobrepostas(
                    beneficiario_id=autorizacao.beneficiario_id,
                    data_inicio=data_inicio,
                    data_fim=data_fim,
                    sala_id=sala_id,
                    recurso_id=recurso_id,
                    excluir_id=autorizacao.pk,
                ).exists()
                autorizacao.rules.validar_sem_sobreposicao(ha_sobreposicao)

                autorizacao.sala_id = sala_id
                autorizacao.recurso_id = recurso_id
                autorizacao.data_inicio = data_inicio
                autorizacao.data_fim = data_fim
                autorizacao.observacao = observacao
                autorizacao.save()
                return autorizacao
        except Exception as e:
            self.relancar_ou_erro_sistema(e, 'Não foi possível atualizar a autorização.', logger)
