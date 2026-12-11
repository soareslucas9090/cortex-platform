from datetime import date

from django.db.models import F, OuterRef, Prefetch, Q, Subquery
from django.db.models.functions import Coalesce, Lower
from django.utils import timezone

from AppCore.core.helpers.helpers import ModelInstanceHelpers


class AutorizacaoHelpers(ModelInstanceHelpers):

    def buscar_beneficiario(self, beneficiario_id):
        from Identidade.usuarios.models import Usuario
        return Usuario.objects.filter(pk=beneficiario_id).first()

    def buscar_sala(self, sala_id):
        from Infraestrutura.salas.models import Sala
        return Sala.objects.filter(pk=sala_id).first()

    def buscar_recurso(self, recurso_id):
        from Infraestrutura.recursos.models import Recurso
        return Recurso.objects.filter(pk=recurso_id).first()

    ORDENACOES = {
        'sala': '_ordenacao_sala',
        'beneficiario': '_ordenacao_beneficiario',
        'curso': '_ordenacao_curso',
        'recurso': '_ordenacao_recurso',
        'data_fim': 'data_fim',
    }

    def queryset_detalhado(self):
        """Carrega os relacionamentos exibidos pela API sem consultas por linha."""
        from Academico.aluno_cursos.models import AlunoCurso
        from .models import Autorizacao

        cursos_ativos = AlunoCurso.objects.filter(ativo=True).select_related('curso').order_by(
            Lower('curso__nome'),
            'curso_id',
        )
        return Autorizacao.objects.select_related(
            'beneficiario',
            'concedente',
            'sala',
            'recurso',
            'recurso__sala',
            'revogador',
        ).prefetch_related(
            Prefetch(
                'beneficiario__aluno__vinculos_cursos',
                queryset=cursos_ativos,
                to_attr='cursos_ativos_autorizacao',
            ),
        )

    def obter_detalhado(self, autorizacao_id):
        """Obtém uma autorização com os relacionamentos usados na resposta."""
        return self.queryset_detalhado().get(pk=autorizacao_id)

    def esta_vigente(self, data_referencia: date | None = None) -> bool:
        """Autorização não revogada e dentro do período configurado."""
        autorizacao = self.object_instance
        if autorizacao.revogado_em is not None:
            return False
        referencia = data_referencia or timezone.localdate()
        if autorizacao.data_inicio > referencia:
            return False
        if autorizacao.data_fim is not None and autorizacao.data_fim < referencia:
            return False
        return True

    def usuario_tem_autorizacao_vigente_para_recurso(
        self,
        usuario,
        recurso,
        data_referencia: date | None = None,
    ) -> bool:
        """
        Verifica autorização direta no recurso ou por sala.
        Autorização por sala cobre recursos futuros da mesma sala (avaliação em runtime).
        """
        from .models import Autorizacao

        referencia = data_referencia or timezone.localdate()
        filtro_vigencia = Q(revogado_em__isnull=True, data_inicio__lte=referencia) & (
            Q(data_fim__isnull=True) | Q(data_fim__gte=referencia)
        )
        filtro_alvo = Q(recurso=recurso)
        if recurso.sala_id:
            filtro_alvo |= Q(sala_id=recurso.sala_id)

        return Autorizacao.objects.filter(
            filtro_vigencia,
            beneficiario=usuario,
        ).filter(filtro_alvo).exists()

    def travar_beneficiario(self, beneficiario_id: int):
        """Adquire lock no registro do beneficiário para serializar validações concorrentes."""
        from django.apps import apps
        from django.conf import settings

        Usuario = apps.get_model(settings.AUTH_USER_MODEL)
        Usuario.objects.select_for_update().filter(pk=beneficiario_id).first()

    def buscar_nao_revogadas_sobrepostas(
        self,
        beneficiario_id: int,
        data_inicio: date,
        data_fim: date | None = None,
        sala_id=None,
        recurso_id=None,
        excluir_id=None,
    ):
        """Retorna autorizações não revogadas cujo período intersecta o informado."""
        from .models import Autorizacao

        qs = Autorizacao.objects.filter(
            revogado_em__isnull=True,
            beneficiario_id=beneficiario_id,
        )
        if sala_id is not None:
            qs = qs.filter(sala_id=sala_id)
        if recurso_id is not None:
            qs = qs.filter(recurso_id=recurso_id)
        if excluir_id is not None:
            qs = qs.exclude(pk=excluir_id)

        filtro_periodo = Q(Q(data_fim__isnull=True) | Q(data_fim__gte=data_inicio))
        if data_fim is not None:
            filtro_periodo = Q(data_inicio__lte=data_fim) & filtro_periodo

        return qs.filter(filtro_periodo)

    def listar_para_filtros(
        self,
        beneficiario_id=None,
        sala_id=None,
        recurso_id=None,
        vigente=None,
        tipo_recurso=None,
        busca=None,
        ordenacao=None,
        data_referencia: date | None = None,
    ):
        """Lista autorizações com filtros opcionais de beneficiário, alvo e vigência."""
        from Academico.aluno_cursos.models import AlunoCurso
        from .models import Autorizacao

        qs = self.queryset_detalhado()

        if beneficiario_id is not None:
            qs = qs.filter(beneficiario_id=beneficiario_id)
        if sala_id is not None:
            qs = qs.filter(Q(sala_id=sala_id) | Q(recurso__sala_id=sala_id))
        if recurso_id is not None:
            qs = qs.filter(recurso_id=recurso_id)
        if vigente is not None:
            referencia = data_referencia or timezone.localdate()
            filtro_vigencia = Q(revogado_em__isnull=True, data_inicio__lte=referencia) & (
                Q(data_fim__isnull=True) | Q(data_fim__gte=referencia)
            )
            qs = qs.filter(filtro_vigencia) if vigente else qs.exclude(filtro_vigencia)

        if tipo_recurso is not None:
            qs = qs.filter(Q(recurso__tipo=tipo_recurso) | Q(recurso__isnull=True))

        if busca:
            termo = busca.strip()
            digitos = ''.join(caractere for caractere in termo if caractere.isdigit())
            filtro_busca = (
                Q(beneficiario__nome__icontains=termo)
                | Q(sala__nome__icontains=termo)
                | Q(recurso__sala__nome__icontains=termo)
                | Q(recurso__codigo__icontains=termo)
                | Q(recurso__descricao__icontains=termo)
            )
            if digitos and not any(caractere.isalpha() for caractere in termo):
                filtro_busca |= Q(beneficiario__cpf__icontains=digitos)
            qs = qs.filter(filtro_busca)

        campo_ordenacao = ordenacao.lstrip('-') if ordenacao else None
        if campo_ordenacao in self.ORDENACOES:
            descendente = ordenacao.startswith('-')
            if campo_ordenacao == 'sala':
                qs = qs.annotate(
                    _ordenacao_sala=Lower(Coalesce('sala__nome', 'recurso__sala__nome')),
                )
            elif campo_ordenacao == 'beneficiario':
                qs = qs.annotate(_ordenacao_beneficiario=Lower('beneficiario__nome'))
            elif campo_ordenacao == 'curso':
                primeiro_curso = AlunoCurso.objects.filter(
                    aluno__usuario_id=OuterRef('beneficiario_id'),
                    ativo=True,
                ).order_by(Lower('curso__nome'), 'curso_id').values('curso__nome')[:1]
                qs = qs.annotate(_ordenacao_curso=Lower(Subquery(primeiro_curso)))
            elif campo_ordenacao == 'recurso':
                qs = qs.annotate(_ordenacao_recurso=Lower('recurso__tipo'))

            campo = self.ORDENACOES[campo_ordenacao]
            expressao = F(campo).desc(nulls_last=True) if descendente else F(campo).asc(nulls_last=True)
            qs = qs.order_by(expressao, 'id')
        else:
            qs = qs.order_by('beneficiario__nome', 'recurso__codigo', 'sala__bloco__nome', 'sala__nome', 'id')
        return qs
