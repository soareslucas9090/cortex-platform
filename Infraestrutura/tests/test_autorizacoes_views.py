import datetime

from django.urls import reverse
from django.utils import timezone

from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from Academico.aluno_cursos.models import AlunoCurso
from Academico.alunos.models import Aluno
from Academico.cursos.models import Curso
from Identidade.usuarios.models import Usuario
from Infraestrutura.autorizacoes.models import Autorizacao
from Infraestrutura.blocos.models import Bloco
from Infraestrutura.permissoes.models import PermissaoFuncaoInfraestrutura
from Infraestrutura.recursos.choices import TipoRecurso
from Infraestrutura.recursos.models import Recurso
from Infraestrutura.salas.models import Sala
from Organizacional.funcoes.models import Funcao
from Organizacional.setores.models import Setor
from Organizacional.vinculos.models import SetorVinculo


def obter_tokens(usuario):
    refresh = RefreshToken.for_user(usuario)
    return str(refresh.access_token)


def criar_usuario(cpf, nome='Usuário Teste'):
    return Usuario.objects.create_user(cpf=cpf, password='Senha@123', nome=nome)


def conceder_capacidade_autorizar(usuario):
    funcao = Funcao.objects.create(papel_funcao=f'AUT_{usuario.cpf}', descricao='Autorizador')
    setor = Setor.objects.create(sigla=f'A{usuario.cpf[-3:]}', nome='Setor Autorizador')
    PermissaoFuncaoInfraestrutura().business.criar_permissao(funcao_id=funcao.pk, autorizar=True)
    SetorVinculo.objects.create(usuario=usuario, setor=setor, funcao=funcao)
    return usuario


class AutorizacoesViewsTest(APITestCase):

    def setUp(self):
        self.usuario_l1 = criar_usuario('12121212121', nome='Aluno')
        self.autorizador = conceder_capacidade_autorizar(
            criar_usuario('13131313131', nome='Autorizador API'),
        )
        self.beneficiario = criar_usuario('14141414141', nome='Beneficiário API')
        self.token_l1 = obter_tokens(self.usuario_l1)
        self.token_autorizador = obter_tokens(self.autorizador)
        self.bloco = Bloco.objects.create(nome='Bloco API')
        self.sala = Sala.objects.create(bloco=self.bloco, nome='Sala API')
        self.url_lista = reverse('infraestrutura:autorizacoes-list')
        self.hoje = timezone.localdate().isoformat()

    def test_l1_nao_pode_conceder_autorizacao(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_l1}')
        resposta = self.client.post(self.url_lista, {
            'beneficiario_id': self.beneficiario.pk,
            'sala_id': self.sala.pk,
            'data_inicio': self.hoje,
        })
        self.assertEqual(resposta.status_code, status.HTTP_403_FORBIDDEN)

    def test_autorizador_concede_lista_e_revoga(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')

        resposta = self.client.post(self.url_lista, {
            'beneficiario_id': self.beneficiario.pk,
            'sala_id': self.sala.pk,
            'data_inicio': self.hoje,
            'observacao': 'Acesso temporário',
        })
        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)
        autorizacao_id = resposta.data['dados']['id']
        self.assertEqual(resposta.data['dados']['beneficiario']['id'], self.beneficiario.pk)
        self.assertTrue(resposta.data['dados']['vigente'])

        resposta = self.client.get(self.url_lista, {'beneficiario_id': self.beneficiario.pk})
        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertGreaterEqual(len(resposta.data['dados']), 1)

        url_revogar = reverse('infraestrutura:autorizacao-revogar', kwargs={'pk': autorizacao_id})
        resposta = self.client.post(url_revogar)
        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertFalse(resposta.data['dados']['vigente'])
        self.assertIsNotNone(Autorizacao.objects.get(pk=autorizacao_id).revogado_em)

    def test_filtros_invalidos_sao_ignorados(self):
        autorizacao = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=timezone.localdate(),
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        resposta = self.client.get(self.url_lista, {
            'beneficiario_id': '0',
            'sala_id': 'abc',
            'recurso_id': '-1',
            'vigente': 'talvez',
            'tipo_recurso': 'desconhecido',
            'ordenacao': 'desconhecida',
        })
        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertEqual(resposta.data['count'], 1)
        self.assertEqual(resposta.data['dados'][0]['id'], autorizacao.pk)

    def test_xor_sala_e_recurso_retorna_400(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        resposta = self.client.post(self.url_lista, {
            'beneficiario_id': self.beneficiario.pk,
            'sala_id': self.sala.pk,
            'recurso_id': 1,
            'data_inicio': self.hoje,
        })
        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_duplicata_mesmo_beneficiario_recurso_periodo_retorna_400(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        from Infraestrutura.recursos.choices import TipoRecurso
        from Infraestrutura.recursos.models import Recurso

        recurso = Recurso.objects.create(
            codigo='CHV-DUP',
            tipo=TipoRecurso.CHAVE,
            sala=self.sala,
        )
        payload = {
            'beneficiario_id': self.beneficiario.pk,
            'recurso_id': recurso.pk,
            'data_inicio': self.hoje,
        }
        resposta = self.client.post(self.url_lista, payload)
        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)

        resposta = self.client.post(self.url_lista, payload)
        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_reativar_autorizacao_revogada(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        from Infraestrutura.recursos.choices import TipoRecurso
        from Infraestrutura.recursos.models import Recurso

        recurso = Recurso.objects.create(
            codigo='CHV-REAT',
            tipo=TipoRecurso.CHAVE,
            sala=self.sala,
        )
        resposta = self.client.post(self.url_lista, {
            'beneficiario_id': self.beneficiario.pk,
            'recurso_id': recurso.pk,
            'data_inicio': self.hoje,
        })
        autorizacao_id = resposta.data['dados']['id']

        url_revogar = reverse('infraestrutura:autorizacao-revogar', kwargs={'pk': autorizacao_id})
        self.client.post(url_revogar)

        url_reativar = reverse('infraestrutura:autorizacao-reativar', kwargs={'pk': autorizacao_id})
        resposta = self.client.post(url_reativar)
        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertTrue(resposta.data['dados']['vigente'])
        self.assertIsNone(resposta.data['dados']['revogado_em'])

    def test_reativar_com_sobreposicao_retorna_400(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        from Infraestrutura.recursos.choices import TipoRecurso
        from Infraestrutura.recursos.models import Recurso

        recurso = Recurso.objects.create(
            codigo='CHV-REAT2',
            tipo=TipoRecurso.CHAVE,
            sala=self.sala,
        )
        payload = {
            'beneficiario_id': self.beneficiario.pk,
            'recurso_id': recurso.pk,
            'data_inicio': self.hoje,
        }
        resposta = self.client.post(self.url_lista, payload)
        autorizacao_id = resposta.data['dados']['id']

        url_revogar = reverse('infraestrutura:autorizacao-revogar', kwargs={'pk': autorizacao_id})
        self.client.post(url_revogar)

        resposta = self.client.post(self.url_lista, payload)
        self.assertEqual(resposta.status_code, status.HTTP_201_CREATED)

        url_reativar = reverse('infraestrutura:autorizacao-reativar', kwargs={'pk': autorizacao_id})
        resposta = self.client.post(url_reativar)
        self.assertEqual(resposta.status_code, status.HTTP_400_BAD_REQUEST)

    def test_filtro_sala_inclui_autorizacao_direta_e_por_recurso(self):
        recurso = Recurso.objects.create(
            codigo='CHV-SALA-FILTRO',
            tipo=TipoRecurso.CHAVE,
            sala=self.sala,
        )
        direta = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=timezone.localdate(),
        )
        por_recurso = Autorizacao.objects.create(
            beneficiario=self.usuario_l1,
            concedente=self.autorizador,
            recurso=recurso,
            data_inicio=timezone.localdate(),
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        resposta = self.client.get(self.url_lista, {'sala_id': self.sala.pk})

        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item['id'] for item in resposta.data['dados']},
            {direta.pk, por_recurso.pk},
        )

    def test_tipo_recurso_inclui_autorizacao_da_sala_inteira(self):
        chave = Recurso.objects.create(
            codigo='CHV-TIPO',
            tipo=TipoRecurso.CHAVE,
            sala=self.sala,
        )
        midia = Recurso.objects.create(
            codigo='MID-TIPO',
            tipo=TipoRecurso.MIDIA,
            sala=self.sala,
        )
        todos = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=timezone.localdate(),
        )
        somente_chave = Autorizacao.objects.create(
            beneficiario=self.usuario_l1,
            concedente=self.autorizador,
            recurso=chave,
            data_inicio=timezone.localdate(),
        )
        outro_usuario = criar_usuario('15151515151', nome='Outro beneficiário')
        Autorizacao.objects.create(
            beneficiario=outro_usuario,
            concedente=self.autorizador,
            recurso=midia,
            data_inicio=timezone.localdate(),
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        resposta = self.client.get(self.url_lista, {'tipo_recurso': TipoRecurso.CHAVE})

        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item['id'] for item in resposta.data['dados']},
            {todos.pk, somente_chave.pk},
        )

        resposta_invalida = self.client.get(self.url_lista, {'tipo_recurso': 'invalido'})
        self.assertEqual(resposta_invalida.status_code, status.HTTP_200_OK)
        self.assertEqual(resposta_invalida.data['count'], 3)

    def test_busca_considera_cpf_sala_codigo_e_descricao(self):
        recurso = Recurso.objects.create(
            codigo='CHV-BUSCA-99',
            tipo=TipoRecurso.CHAVE,
            sala=self.sala,
            descricao='Chave do laboratório especial',
        )
        autorizacao = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            recurso=recurso,
            data_inicio=timezone.localdate(),
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')

        for termo in ('Beneficiário', '141.414.141-41', 'Sala API', 'CHV-BUSCA', 'laboratório'):
            with self.subTest(termo=termo):
                resposta = self.client.get(self.url_lista, {'busca': termo})
                self.assertEqual(resposta.status_code, status.HTTP_200_OK)
                self.assertEqual([item['id'] for item in resposta.data['dados']], [autorizacao.pk])

    def test_cursos_sao_retornados_e_ordenacao_usa_primeiro_alfabetico(self):
        beneficiario_a = criar_usuario('16161616161', nome='Beneficiário Z')
        aluno_a = Aluno.objects.create(usuario=beneficiario_a)
        curso_z = Curso.objects.create(nome='Zootecnia', codigo_curso='ZOO-AUT')
        curso_b = Curso.objects.create(nome='Biologia', codigo_curso='BIO-AUT')
        AlunoCurso.objects.create(aluno=aluno_a, curso=curso_z, ativo=True)
        AlunoCurso.objects.create(aluno=aluno_a, curso=curso_b, ativo=True)

        beneficiario_b = criar_usuario('17171717171', nome='Beneficiário A')
        aluno_b = Aluno.objects.create(usuario=beneficiario_b)
        curso_q = Curso.objects.create(nome='Química', codigo_curso='QUI-AUT')
        AlunoCurso.objects.create(aluno=aluno_b, curso=curso_q, ativo=True)

        autorizacao_biologia = Autorizacao.objects.create(
            beneficiario=beneficiario_a,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=timezone.localdate(),
        )
        autorizacao_quimica = Autorizacao.objects.create(
            beneficiario=beneficiario_b,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=timezone.localdate(),
        )
        sem_curso = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=timezone.localdate(),
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        resposta = self.client.get(self.url_lista, {'ordenacao': 'curso'})

        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in resposta.data['dados']],
            [autorizacao_biologia.pk, autorizacao_quimica.pk, sem_curso.pk],
        )
        self.assertEqual(
            [curso['nome'] for curso in resposta.data['dados'][0]['cursos']],
            ['Biologia', 'Zootecnia'],
        )

    def test_ordenacao_data_fim_mantem_nulos_no_final(self):
        hoje = timezone.localdate()
        primeiro = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=hoje,
            data_fim=hoje + datetime.timedelta(days=1),
        )
        outro_usuario = criar_usuario('18181818181', nome='Outro com data')
        ultimo_com_data = Autorizacao.objects.create(
            beneficiario=outro_usuario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=hoje,
            data_fim=hoje + datetime.timedelta(days=5),
        )
        sem_data_usuario = criar_usuario('19191919191', nome='Sem data')
        sem_data = Autorizacao.objects.create(
            beneficiario=sem_data_usuario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=hoje,
        )
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')

        crescente = self.client.get(self.url_lista, {'ordenacao': 'data_fim'})
        decrescente = self.client.get(self.url_lista, {'ordenacao': '-data_fim'})

        self.assertEqual(
            [item['id'] for item in crescente.data['dados']],
            [primeiro.pk, ultimo_com_data.pk, sem_data.pk],
        )
        self.assertEqual(
            [item['id'] for item in decrescente.data['dados']],
            [ultimo_com_data.pk, primeiro.pk, sem_data.pk],
        )

    def test_ordenacoes_sala_beneficiario_recurso_e_desempate_por_id(self):
        sala_a = Sala.objects.create(bloco=self.bloco, nome='Sala Alfa')
        sala_z = Sala.objects.create(bloco=self.bloco, nome='Sala Zulu')
        recurso_midia = Recurso.objects.create(
            codigo='MID-ORD',
            tipo=TipoRecurso.MIDIA,
            sala=sala_z,
            descricao='Projetor da sala Zulu',
        )
        recurso_chave = Recurso.objects.create(
            codigo='CHV-ORD',
            tipo=TipoRecurso.CHAVE,
            sala=sala_a,
            descricao='Chave da sala Alfa',
        )

        usuario_a = criar_usuario('21212121211', nome='Ana Maria')
        usuario_z = criar_usuario('22222222222', nome='Zeca Silva')

        aut_sala_direta = Autorizacao.objects.create(
            beneficiario=usuario_z,
            concedente=self.autorizador,
            sala=sala_a,
            data_inicio=timezone.localdate(),
        )
        aut_recurso_midia = Autorizacao.objects.create(
            beneficiario=usuario_a,
            concedente=self.autorizador,
            recurso=recurso_midia,
            data_inicio=timezone.localdate(),
        )
        aut_recurso_chave = Autorizacao.objects.create(
            beneficiario=usuario_a,
            concedente=self.autorizador,
            recurso=recurso_chave,
            data_inicio=timezone.localdate(),
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')

        # Ordenação por sala (direta + sala do recurso) com desempate por id
        resp_sala = self.client.get(self.url_lista, {'ordenacao': 'sala'})
        self.assertEqual(
            [item['id'] for item in resp_sala.data['dados']],
            [aut_sala_direta.pk, aut_recurso_chave.pk, aut_recurso_midia.pk],
        )
        resp_sala_desc = self.client.get(self.url_lista, {'ordenacao': '-sala'})
        self.assertEqual(
            [item['id'] for item in resp_sala_desc.data['dados']],
            [aut_recurso_midia.pk, aut_sala_direta.pk, aut_recurso_chave.pk],
        )

        # Ordenação por beneficiário com desempate por id
        resp_benef = self.client.get(self.url_lista, {'ordenacao': 'beneficiario'})
        self.assertEqual(
            [item['id'] for item in resp_benef.data['dados']],
            [aut_recurso_midia.pk, aut_recurso_chave.pk, aut_sala_direta.pk],
        )
        resp_benef_desc = self.client.get(self.url_lista, {'ordenacao': '-beneficiario'})
        self.assertEqual(
            [item['id'] for item in resp_benef_desc.data['dados']],
            [aut_sala_direta.pk, aut_recurso_midia.pk, aut_recurso_chave.pk],
        )

        # Ordenação por recurso (tipo) mantém autorização de sala (nulo) sempre no final
        resp_rec = self.client.get(self.url_lista, {'ordenacao': 'recurso'})
        self.assertEqual(
            [item['id'] for item in resp_rec.data['dados']],
            [aut_recurso_chave.pk, aut_recurso_midia.pk, aut_sala_direta.pk],
        )
        resp_rec_desc = self.client.get(self.url_lista, {'ordenacao': '-recurso'})
        self.assertEqual(
            [item['id'] for item in resp_rec_desc.data['dados']],
            [aut_recurso_midia.pk, aut_recurso_chave.pk, aut_sala_direta.pk],
        )

        # Ordenação inválida é ignorada mantendo ordenação padrão (200 OK)
        resp_invalida = self.client.get(self.url_lista, {'ordenacao': 'invalida'})
        resp_padrao = self.client.get(self.url_lista)
        self.assertEqual(resp_invalida.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in resp_invalida.data['dados']],
            [item['id'] for item in resp_padrao.data['dados']],
        )

    def test_ordenacao_curso_decrescente_mantem_sem_curso_no_final_e_ignora_inativo(self):
        benef_b = criar_usuario('23232323231', nome='Aluno B')
        aluno_b = Aluno.objects.create(usuario=benef_b)
        curso_a_inativo = Curso.objects.create(nome='Administração', codigo_curso='ADM-INAT')
        curso_b = Curso.objects.create(nome='Biologia', codigo_curso='BIO-AT')
        AlunoCurso.objects.create(aluno=aluno_b, curso=curso_a_inativo, ativo=False)
        AlunoCurso.objects.create(aluno=aluno_b, curso=curso_b, ativo=True)

        benef_q = criar_usuario('24242424241', nome='Aluno Q')
        aluno_q = Aluno.objects.create(usuario=benef_q)
        curso_q = Curso.objects.create(nome='Química', codigo_curso='QUI-AT')
        AlunoCurso.objects.create(aluno=aluno_q, curso=curso_q, ativo=True)

        aut_bio = Autorizacao.objects.create(
            beneficiario=benef_b,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=timezone.localdate(),
        )
        aut_qui = Autorizacao.objects.create(
            beneficiario=benef_q,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=timezone.localdate(),
        )
        aut_sem_curso = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=timezone.localdate(),
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        resp_desc = self.client.get(self.url_lista, {'ordenacao': '-curso'})
        self.assertEqual(resp_desc.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item['id'] for item in resp_desc.data['dados']],
            [aut_qui.pk, aut_bio.pk, aut_sem_curso.pk],
        )
        # Apenas cursos ativos são retornados
        dados_bio = next(item for item in resp_desc.data['dados'] if item['id'] == aut_bio.pk)
        self.assertEqual([c['nome'] for c in dados_bio['cursos']], ['Biologia'])

    def test_filtros_e_busca_combinados_com_paginacao_e_resumo_recurso(self):
        sala_10 = Sala.objects.create(bloco=self.bloco, nome='Sala Combinada')
        material = Recurso.objects.create(
            codigo='MAT-COMB-1',
            tipo=TipoRecurso.MATERIAL_DIDATICO,
            sala=sala_10,
            descricao='Kit de microscópio',
        )
        chave = Recurso.objects.create(
            codigo='CHV-COMB-2',
            tipo=TipoRecurso.CHAVE,
            sala=sala_10,
            descricao='Chave reserva',
        )
        benef_1 = criar_usuario('25252525251', nome='Mateus Combinado 1')
        benef_2 = criar_usuario('26262626261', nome='Mateus Combinado 2')

        aut_sala = Autorizacao.objects.create(
            beneficiario=benef_1,
            concedente=self.autorizador,
            sala=sala_10,
            data_inicio=timezone.localdate(),
        )
        aut_mat = Autorizacao.objects.create(
            beneficiario=benef_2,
            concedente=self.autorizador,
            recurso=material,
            data_inicio=timezone.localdate(),
        )
        Autorizacao.objects.create(
            beneficiario=benef_2,
            concedente=self.autorizador,
            recurso=chave,
            data_inicio=timezone.localdate(),
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        pagina_1 = self.client.get(self.url_lista, {
            'sala_id': sala_10.pk,
            'tipo_recurso': TipoRecurso.MATERIAL_DIDATICO,
            'busca': 'Mateus',
            'ordenacao': '-beneficiario',
            'paginacao': 1,
            'page': 1,
        })
        pagina_2 = self.client.get(self.url_lista, {
            'sala_id': sala_10.pk,
            'tipo_recurso': TipoRecurso.MATERIAL_DIDATICO,
            'busca': 'Mateus',
            'ordenacao': '-beneficiario',
            'paginacao': 1,
            'page': 2,
        })

        self.assertEqual(pagina_1.status_code, status.HTTP_200_OK)
        self.assertEqual(pagina_1.data['count'], 2)
        self.assertEqual(pagina_1.data['dados'][0]['id'], aut_mat.pk)
        recurso_resp = pagina_1.data['dados'][0]['recurso']
        self.assertEqual(recurso_resp['descricao'], 'Kit de microscópio')
        self.assertEqual(recurso_resp['tipo'], TipoRecurso.MATERIAL_DIDATICO)
        self.assertEqual(recurso_resp['sala']['id'], sala_10.pk)
        self.assertEqual(recurso_resp['sala']['nome'], 'Sala Combinada')

        self.assertEqual(pagina_2.status_code, status.HTTP_200_OK)
        self.assertEqual(pagina_2.data['dados'][0]['id'], aut_sala.pk)

    def test_periodo_invalido_e_reativar_expirada_retornam_400(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        hoje = timezone.localdate()

        resp_periodo = self.client.post(self.url_lista, {
            'beneficiario_id': self.beneficiario.pk,
            'sala_id': self.sala.pk,
            'data_inicio': hoje.isoformat(),
            'data_fim': (hoje - datetime.timedelta(days=1)).isoformat(),
        })
        self.assertEqual(resp_periodo.status_code, status.HTTP_400_BAD_REQUEST)

        expirada = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=hoje - datetime.timedelta(days=5),
            data_fim=hoje - datetime.timedelta(days=1),
        )
        self.client.post(reverse('infraestrutura:autorizacao-revogar', kwargs={'pk': expirada.pk}))
        resp_reativar = self.client.post(reverse('infraestrutura:autorizacao-reativar', kwargs={'pk': expirada.pk}))
        self.assertEqual(resp_reativar.status_code, status.HTTP_400_BAD_REQUEST)

    def test_openapi_lista_autorizacoes_expoe_novos_parametros(self):
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        resposta = self.client.get(reverse('schema'), {'format': 'json'})
        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        paths = resposta.json()['paths']
        operacao = paths['/cortex/infraestrutura/autorizacoes/']['get']
        nomes_parametros = {param['name'] for param in operacao['parameters']}
        self.assertTrue({'busca', 'tipo_recurso', 'ordenacao', 'sala_id'}.issubset(nomes_parametros))
        self.assertIn('patch', paths['/cortex/infraestrutura/autorizacoes/{id}/'])

    def test_patch_atualiza_alvo_xor_periodo_e_observacao(self):
        recurso = Recurso.objects.create(
            codigo='CHV-PATCH',
            tipo=TipoRecurso.CHAVE,
            sala=self.sala,
            descricao='Chave para PATCH',
        )
        autorizacao = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=timezone.localdate(),
        )
        url_detalhe = reverse('infraestrutura:autorizacao-detail', kwargs={'pk': autorizacao.pk})

        # L1 não pode editar
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_l1}')
        resp_l1 = self.client.patch(url_detalhe, {'observacao': 'Sem permissão'}, format='json')
        self.assertEqual(resp_l1.status_code, status.HTTP_403_FORBIDDEN)

        # Autorizador troca sala por recurso e define data_fim e observacao
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        nova_data_fim = (timezone.localdate() + datetime.timedelta(days=15)).isoformat()
        resp_ok = self.client.patch(
            url_detalhe,
            {
                'sala_id': None,
                'recurso_id': recurso.pk,
                'data_fim': nova_data_fim,
                'observacao': 'Editada via PATCH',
            },
            format='json',
        )
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)
        self.assertIsNone(resp_ok.data['dados']['sala'])
        self.assertEqual(resp_ok.data['dados']['recurso']['id'], recurso.pk)
        self.assertEqual(resp_ok.data['dados']['data_fim'], nova_data_fim)
        self.assertEqual(resp_ok.data['dados']['observacao'], 'Editada via PATCH')

        # Remoção de data_fim (permanente) preservando recurso atual
        resp_perm = self.client.patch(url_detalhe, {'data_fim': None}, format='json')
        self.assertEqual(resp_perm.status_code, status.HTTP_200_OK)
        self.assertIsNone(resp_perm.data['dados']['data_fim'])
        self.assertEqual(resp_perm.data['dados']['recurso']['id'], recurso.pk)

    def test_patch_rejeita_xor_invalido_periodo_sobreposicao_e_revogada(self):
        recurso = Recurso.objects.create(
            codigo='CHV-PATCH-ERR',
            tipo=TipoRecurso.CHAVE,
            sala=self.sala,
        )
        hoje = timezone.localdate()
        autorizacao = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=hoje,
        )
        conflitante = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            recurso=recurso,
            data_inicio=hoje,
        )
        url_detalhe = reverse('infraestrutura:autorizacao-detail', kwargs={'pk': autorizacao.pk})
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')

        # XOR inválido (ambos nulos)
        resp_nulos = self.client.patch(url_detalhe, {'sala_id': None, 'recurso_id': None}, format='json')
        self.assertEqual(resp_nulos.status_code, status.HTTP_400_BAD_REQUEST)

        # XOR inválido (envia recurso_id sem limpar sala_id)
        resp_ambos = self.client.patch(url_detalhe, {'recurso_id': recurso.pk}, format='json')
        self.assertEqual(resp_ambos.status_code, status.HTTP_400_BAD_REQUEST)

        # Período inválido
        resp_periodo = self.client.patch(
            url_detalhe,
            {'data_fim': (hoje - datetime.timedelta(days=1)).isoformat()},
            format='json',
        )
        self.assertEqual(resp_periodo.status_code, status.HTTP_400_BAD_REQUEST)

        # Sobreposição ao trocar alvo para recurso que já possui autorização vigente
        resp_sobreposicao = self.client.patch(
            url_detalhe,
            {'sala_id': None, 'recurso_id': conflitante.recurso_id},
            format='json',
        )
        self.assertEqual(resp_sobreposicao.status_code, status.HTTP_400_BAD_REQUEST)

        # Não permite editar autorização expirada
        hoje = timezone.localdate()
        expirada = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=self.sala,
            data_inicio=hoje - datetime.timedelta(days=5),
            data_fim=hoje - datetime.timedelta(days=1),
        )
        resp_expirada = self.client.patch(
            reverse('infraestrutura:autorizacao-detail', kwargs={'pk': expirada.pk}),
            {'data_fim': (hoje + datetime.timedelta(days=5)).isoformat()},
            format='json',
        )
        self.assertEqual(resp_expirada.status_code, status.HTTP_400_BAD_REQUEST)

        # Não permite editar autorização revogada
        self.client.post(reverse('infraestrutura:autorizacao-revogar', kwargs={'pk': autorizacao.pk}))
        resp_revogada = self.client.patch(url_detalhe, {'observacao': 'Após revogar'}, format='json')
        self.assertEqual(resp_revogada.status_code, status.HTTP_400_BAD_REQUEST)

    def test_busca_textual_com_digitos_nao_casa_cpf_de_outra_sala(self):
        sala_101 = Sala.objects.create(bloco=self.bloco, nome='Sala 101')
        sala_202 = Sala.objects.create(bloco=self.bloco, nome='Sala 202')
        benef_cpf_101 = criar_usuario('27272710127', nome='Maria Sem Ligação')

        aut_101 = Autorizacao.objects.create(
            beneficiario=self.beneficiario,
            concedente=self.autorizador,
            sala=sala_101,
            data_inicio=timezone.localdate(),
        )
        Autorizacao.objects.create(
            beneficiario=benef_cpf_101,
            concedente=self.autorizador,
            sala=sala_202,
            data_inicio=timezone.localdate(),
        )

        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {self.token_autorizador}')
        resposta = self.client.get(self.url_lista, {'busca': 'Sala 101'})
        self.assertEqual(resposta.status_code, status.HTTP_200_OK)
        self.assertEqual([item['id'] for item in resposta.data['dados']], [aut_101.pk])
