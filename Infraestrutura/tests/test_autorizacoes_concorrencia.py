from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.db import close_old_connections, connection
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient, APITransactionTestCase
from rest_framework_simplejwt.tokens import RefreshToken

from Identidade.usuarios.models import Usuario
from Infraestrutura.autorizacoes.models import Autorizacao
from Infraestrutura.blocos.models import Bloco
from Infraestrutura.permissoes.models import PermissaoFuncaoInfraestrutura
from Infraestrutura.salas.models import Sala
from Organizacional.funcoes.models import Funcao
from Organizacional.setores.models import Setor
from Organizacional.vinculos.models import SetorVinculo


class AutorizacaoConcorrenciaTest(APITransactionTestCase):
    def test_concessoes_simultaneas_para_mesmo_alvo_nao_duplicam(self):
        if connection.vendor != 'postgresql':
            self.skipTest('select_for_update exige PostgreSQL para esta verificação.')

        concedente = Usuario.objects.create_user(cpf='33333333331', password='Senha@123', nome='Concedente')
        beneficiario = Usuario.objects.create_user(cpf='33333333332', password='Senha@123', nome='Beneficiário')
        funcao = Funcao.objects.create(papel_funcao='AUT_CONCORRENCIA', descricao='Autorizador')
        setor = Setor.objects.create(sigla='ACON', nome='Setor Concorrência')
        PermissaoFuncaoInfraestrutura().business.criar_permissao(funcao_id=funcao.pk, autorizar=True)
        SetorVinculo.objects.create(usuario=concedente, setor=setor, funcao=funcao)
        bloco = Bloco.objects.create(nome='Bloco Concorrência')
        sala = Sala.objects.create(bloco=bloco, nome='Sala Concorrência')
        token = str(RefreshToken.for_user(concedente).access_token)
        url = reverse('infraestrutura:autorizacoes-list')
        barreira = Barrier(2)

        def conceder():
            close_old_connections()
            try:
                client = APIClient()
                client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
                barreira.wait(timeout=10)
                resposta = client.post(url, {
                    'beneficiario_id': beneficiario.pk,
                    'sala_id': sala.pk,
                    'data_inicio': timezone.localdate().isoformat(),
                })
                return resposta.status_code
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(lambda _: conceder(), range(2)))

        self.assertCountEqual(resultados, [201, 400])
        self.assertEqual(Autorizacao.objects.filter(beneficiario=beneficiario, sala=sala).count(), 1)
