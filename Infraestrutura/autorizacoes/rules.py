from django.utils import timezone

from AppCore.core.rules.rules import ModelInstanceRules

from Infraestrutura.permissoes.access import usuario_pode_autorizar_infraestrutura


class AutorizacaoRules(ModelInstanceRules):

    def validar_alvo_xor(self, sala_id=None, recurso_id=None) -> bool:
        """Exige exatamente um alvo: sala ou recurso."""
        tem_sala = sala_id is not None
        tem_recurso = recurso_id is not None
        if tem_sala and tem_recurso:
            self.return_exception('Informe apenas sala ou recurso, não ambos.')
        if not tem_sala and not tem_recurso:
            self.return_exception('Informe sala ou recurso como alvo da autorização.')
        return True

    def validar_vigencia(self, data_inicio, data_fim=None) -> bool:
        """Data de fim, quando informada, deve ser igual ou posterior ao início."""
        if data_fim is not None and data_fim < data_inicio:
            self.return_exception('A data de fim deve ser igual ou posterior à data de início.')
        return True

    def pode_conceder(self, concedente) -> bool:
        """Somente usuários com capacidade autorizar podem conceder."""
        if not usuario_pode_autorizar_infraestrutura(concedente):
            self.return_not_allowed('Você não tem permissão para conceder autorizações.')
        return True

    def pode_editar(self, editor) -> bool:
        """Somente usuários com capacidade autorizar podem editar autorizações vigentes/não expiradas."""
        if not usuario_pode_autorizar_infraestrutura(editor):
            self.return_not_allowed('Você não tem permissão para editar autorizações.')
        if self.object_instance.revogado_em is not None:
            self.return_exception('Não é possível editar uma autorização revogada.')
        if self.object_instance.data_fim is not None and self.object_instance.data_fim < timezone.localdate():
            self.return_exception('Não é possível editar uma autorização já expirada.')
        return True

    def pode_revogar(self, revogador) -> bool:
        """Somente usuários com capacidade autorizar podem revogar."""
        if not usuario_pode_autorizar_infraestrutura(revogador):
            self.return_not_allowed('Você não tem permissão para revogar autorizações.')
        if self.object_instance.revogado_em is not None:
            self.return_exception('Esta autorização já foi revogada.')
        return True

    def validar_beneficiario(self, beneficiario) -> bool:
        """Beneficiário deve existir, estar ativo e não ser conta coletiva."""
        if beneficiario is None:
            self.return_exception('Beneficiário informado não encontrado.')
        if not beneficiario.ativo:
            self.return_exception('O beneficiário informado está inativo.')
        if beneficiario.usuario_coletivo:
            self.return_exception('Conta coletiva não pode receber autorização de retirada.')
        return True

    def validar_sem_sobreposicao(self, ha_sobreposicao: bool) -> bool:
        """Impede autorização com período sobreposto a outra não revogada."""
        if ha_sobreposicao:
            self.return_exception(
                'Já existe autorização não revogada para este beneficiário, alvo e período sobreposto.',
            )
        return True

    def pode_reativar(self, concedente) -> bool:
        """Somente autorizações revogadas e não expiradas podem ser reativadas."""
        if not usuario_pode_autorizar_infraestrutura(concedente):
            self.return_not_allowed('Você não tem permissão para reativar autorizações.')
        if self.object_instance.revogado_em is None:
            self.return_exception('Esta autorização não está revogada.')
        if self.object_instance.data_fim is not None and self.object_instance.data_fim < timezone.localdate():
            self.return_exception('Não é possível reativar uma autorização já expirada.')
        return True

    def validar_alvo_ativo(self, sala=None, recurso=None, sala_informada=False, recurso_informado=False) -> bool:
        """Sala ou recurso informado deve existir e estar ativo."""
        if sala_informada:
            if sala is None:
                self.return_exception('Sala informada não encontrada.')
            if not sala.ativo:
                self.return_exception('A sala informada está inativa.')
        if recurso_informado:
            if recurso is None:
                self.return_exception('Recurso informado não encontrado.')
            if not recurso.ativo:
                self.return_exception('O recurso informado está inativo.')
        return True
