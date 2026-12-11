from .choices import (
    NIVEL_CORTEX,
    PERMISSAO_CORTEX_EDITAR_EU,
    PERMISSAO_CORTEX_EDITAR_TUDO,
    PERMISSAO_CORTEX_LER_TUDO,
)


class PermissaoDocumentacao:
    """Registro de documentação narrativa das permissões por módulo."""

    @classmethod
    def compilar_documentacao(cls) -> list:
        modulos = []
        for attr_name in dir(cls):
            if attr_name.startswith('documentacao_') and attr_name != 'documentacao_':
                metodo = getattr(cls, attr_name)
                if callable(metodo):
                    resultado = metodo()
                    if isinstance(resultado, dict):
                        modulos.append(resultado)
        return sorted(modulos, key=lambda m: m.get('chave', ''))

    @classmethod
    def documentacao_cortex(cls) -> dict:
        return {
            'chave': 'cortex',
            'titulo': 'Cortex (plataforma)',
            'resumo': (
                'Três níveis hierárquicos de acesso derivados da identidade do usuário. '
                'Outros produtos (ex.: Infraestrutura) podem definir níveis ou capacidades próprias em módulos separados.'
            ),
            'texto': (
                'O módulo **cortex** controla o acesso à plataforma principal (Identidade, '
                'Organizacional, Pessoas Institucionais e Acadêmico).\n\n'
                '**Níveis (do menor ao maior):**\n'
                '1. **EDITAR_EU (L1 — Empregado):** lê e edita apenas recursos próprios; '
                'pode consultar catálogos de referência (setores, funções, cargos, cursos).\n'
                '2. **LER_TUDO (L2 — Gerente):** leitura ampla em pessoas, vínculos e empresas; '
                'não pode criar, alterar ou excluir recursos de terceiros.\n'
                '3. **EDITAR_TUDO (L3 — Master):** leitura e escrita em todos os recursos '
                '(staff, admin ou superusuário).\n\n'
                '**Derivação do nível:**\n'
                '- L3: `is_staff`, `is_admin` ou `is_superuser`.\n'
                '- L2: servidor ou terceirizado com perfil ativo.\n'
                '- L1: demais usuários (ex.: aluno).\n\n'
                '**Matriz de leitura:**\n'
                '- Catálogos (setores, funções, cargos, cursos): qualquer autenticado.\n'
                '- Pessoas e vínculos pessoais: L2+ vê todos; L1 vê só o próprio.\n'
                '- Empresas: L2+ vê todas; L1 não vê nenhuma.\n\n'
                '**Escrita:** apenas L3, exceto recursos do próprio usuário (ex.: atualizar '
                'próprio perfil, contatos e endereço). A flag `usuario_coletivo` só pode ser '
                'definida na criação do usuário (L3) ou no Django admin — não no PATCH de '
                'atualização de perfil.\n\n'
                'O payload `user.permissoes` no login/me retorna `{"cortex": "<nível>"}` e '
                'chaves adicionais por módulo: `infraestrutura` (flags booleanas) e '
                '`transporte` (`{"gerenciar": true|false, "motorista": true|false, '
                '"reservar": true|false, "conferir": true|false, '
                '"visualizar_relatorio_alunos": true|false, "bloqueado": true|false, '
                '"faltas": <n>, "bloqueios": <n>}`).'
            ),
            'niveis': [
                {
                    'codigo': PERMISSAO_CORTEX_EDITAR_EU,
                    'ordem': NIVEL_CORTEX[PERMISSAO_CORTEX_EDITAR_EU],
                    'nome': 'Empregado',
                    'descricao': 'Acesso ao próprio registro e catálogos de referência.',
                },
                {
                    'codigo': PERMISSAO_CORTEX_LER_TUDO,
                    'ordem': NIVEL_CORTEX[PERMISSAO_CORTEX_LER_TUDO],
                    'nome': 'Gerente',
                    'descricao': 'Leitura ampla; escrita bloqueada exceto no próprio usuário.',
                },
                {
                    'codigo': PERMISSAO_CORTEX_EDITAR_TUDO,
                    'ordem': NIVEL_CORTEX[PERMISSAO_CORTEX_EDITAR_TUDO],
                    'nome': 'Master',
                    'descricao': 'Leitura e escrita totais na plataforma.',
                },
            ],
            'exemplos': [
                {
                    'perfil': 'Aluno',
                    'nivel': PERMISSAO_CORTEX_EDITAR_EU,
                    'pode': [
                        'ver e editar o próprio usuário',
                        'ver o próprio perfil de aluno e vínculos aluno-curso',
                        'listar catálogos (setores, funções, cargos, cursos)',
                    ],
                    'nao_pode': [
                        'listar outros usuários ou servidores',
                        'listar empresas',
                        'criar ou alterar setores, cursos ou vínculos de terceiros',
                    ],
                },
                {
                    'perfil': 'Servidor ativo',
                    'nivel': PERMISSAO_CORTEX_LER_TUDO,
                    'pode': [
                        'listar usuários, alunos, servidores e empresas',
                        'ler contatos de outros usuários (somente GET)',
                    ],
                    'nao_pode': [
                        'criar setores ou cursos',
                        'adicionar contato em nome de outro usuário',
                        'alterar dados de terceiros',
                    ],
                },
                {
                    'perfil': 'Staff ou administrador',
                    'nivel': PERMISSAO_CORTEX_EDITAR_TUDO,
                    'pode': [
                        'criar, alterar e desativar qualquer recurso da plataforma',
                        'alterar a senha de outro usuário sem informar a senha atual',
                        'redefinir a senha de outro usuário para o padrão (CPF do aluno ou matrícula do servidor/terceirizado)',
                    ],
                    'nao_pode': [],
                },
            ],
        }

    @classmethod
    def documentacao_infraestrutura(cls) -> dict:
        capacidades = [
            {
                'codigo': 'operar',
                'nome': 'Operar',
                'quem_usa': 'Responsável no balcão',
                'pode': (
                    'Realizar empréstimo, devolver itens, trocar titular; listar e filtrar '
                    'empréstimos de qualquer pessoa; gerar o relatório PDF de empréstimos '
                    '(GET emprestimos/relatorio/pdf/) e buscar pessoas para filtros do relatório '
                    '(GET emprestimos/relatorio/pessoas/).'
                ),
                'nao_sem_capacidade': (
                    'Registrar operações de terceiros; ver histórico amplo de empréstimos.'
                ),
                'descricao': (
                    'Registrar retirada, devolução e troca de titular; consulta ampla de '
                    'empréstimos. Não confere elegibilidade ao solicitante.'
                ),
            },
            {
                'codigo': 'cadastrar',
                'nome': 'Cadastrar',
                'quem_usa': 'TI / gestão estrutural',
                'pode': (
                    'Criar, editar, desativar e reativar blocos, salas, recursos e vínculos '
                    'sala–setor; enviar e remover foto do recurso (POST/DELETE '
                    '/recursos/{pk}/foto/ ou campo foto no multipart do POST de criação).'
                ),
                'nao_sem_capacidade': 'Alterar cadastro estrutural.',
                'descricao': (
                    'Manutenção estrutural: blocos, salas, recursos e vínculos sala–setor, '
                    'incluindo upload e remoção da foto do recurso. Leitura JSON dos catálogos '
                    'permanece aberta a autenticados; o GET da foto do recurso é público '
                    '(proxy da API, bucket S3 privado).'
                ),
            },
            {
                'codigo': 'autorizar',
                'nome': 'Autorizar',
                'quem_usa': 'Coordenação / chefia',
                'pode': 'Listar, conceder, detalhar, editar, revogar e reativar autorizações.',
                'nao_sem_capacidade': 'Gerir autorizações de retirada.',
                'descricao': (
                    'Conceder, listar, detalhar, editar, revogar e reativar autorizações por sala ou recurso.'
                ),
            },
            {
                'codigo': 'retirada_irrestrita',
                'nome': 'Retirada irrestrita',
                'quem_usa': 'Solicitante (ex.: diretor)',
                'pode': (
                    'Ser elegível a qualquer recurso na retirada, sem autorização nem vínculo '
                    'setorial.'
                ),
                'nao_sem_capacidade': (
                    'Receber recurso apenas por autorização, perfil (servidor/terceirizado), '
                    'SalaSetor (chaves) ou outra regra automática.'
                ),
                'descricao': (
                    'Solicitante elegível a qualquer recurso sem autorização explícita. '
                    'Admin/superuser recebem esta flag no bypass de acesso total. '
                    'Complementa (não substitui) as regras automáticas de servidor e terceirizado.'
                ),
            },
        ]
        regras_automaticas = [
            {
                'codigo': 'acesso_total_admin',
                'nome': 'Acesso total (admin/superuser)',
                'descricao': (
                    'is_admin ou is_superuser compilam todas as capacidades como true. '
                    'is_staff sozinho não ativa esse bypass.'
                ),
            },
            {
                'codigo': 'servidor_ativo',
                'nome': 'Servidor ativo',
                'descricao': (
                    'Servidor ativo pode retirar qualquer recurso (chave, mídia ou material '
                    'didático), sem autorização e sem retirada_irrestrita na função.'
                ),
            },
            {
                'codigo': 'terceirizado_ativo',
                'nome': 'Terceirizado ativo',
                'descricao': (
                    'Terceirizado ativo pode retirar qualquer chave, sem autorização. '
                    'Para mídia ou material didático precisa de Autorizacao ou retirada_irrestrita.'
                ),
            },
            {
                'codigo': 'sala_setor',
                'nome': 'Vínculo setorial na sala',
                'descricao': (
                    'SetorVinculo ativo em setor ligado à sala (SalaSetor) libera chave '
                    'daquela sala ao solicitante.'
                ),
            },
            {
                'codigo': 'autorizacao_vigente',
                'nome': 'Autorização vigente',
                'descricao': (
                    'Autorização não revogada no período, no recurso ou na sala, libera o '
                    'recurso correspondente ao beneficiário.'
                ),
            },
        ]
        return {
            'chave': 'infraestrutura',
            'titulo': 'Infraestrutura',
            'resumo': (
                'Capacidades booleanas do módulo de liberação de recursos físicos '
                '(chaves, mídias e materiais didáticos), independentes do nível Cortex L1–L3. '
                'Inclui regras automáticas de elegibilidade do solicitante (servidor, '
                'terceirizado, SalaSetor, autorização e retirada irrestrita).'
            ),
            'texto': (
                'O módulo infraestrutura controla quem opera o balcão (guarda/auxiliar), quem '
                'cadastra a estrutura física, quem autoriza retiradas e quem pode solicitar '
                'recursos. As quatro capacidades no payload são booleanas e independentes dos '
                'níveis Cortex. Use o campo secoes para a documentação detalhada em blocos '
                'renderizáveis; capacidades, regras_automaticas e exemplos trazem a matriz '
                'estruturada.'
            ),
            'secoes': [
                {
                    'titulo': 'Compilação das capacidades (permissoes_infraestrutura)',
                    'itens': [
                        {
                            'destaque': 'Acesso total (bypass)',
                            'texto': (
                                'is_admin ou is_superuser recebem todas as capacidades ligadas '
                                '(operar, cadastrar, autorizar, retirada_irrestrita). is_staff '
                                'não entra nesse bypass (só afeta o nível Cortex L3).'
                            ),
                        },
                        {
                            'destaque': 'Demais usuários',
                            'texto': (
                                'União (OR) de: (1) flags de PermissaoFuncaoInfraestrutura das '
                                'funções dos SetorVinculo ativos (setor e função ativos); '
                                '(2) flags de PermissaoUsuarioInfraestrutura do próprio usuário. '
                                'Sem nenhuma das duas fontes, todas as flags ficam false.'
                            ),
                        },
                        {
                            'destaque': 'Payload típico',
                            'texto': (
                                '{"infraestrutura": {"operar": false, "cadastrar": false, '
                                '"autorizar": false, "retirada_irrestrita": false}}'
                            ),
                        },
                    ],
                },
                {
                    'titulo': 'Leitura e consulta na API',
                    'paragrafos': [
                        (
                            'Leitura de catálogos (blocos, salas, recursos) em JSON: qualquer '
                            'usuário autenticado (GET listagem e detalhe). Escrita exige '
                            'cadastrar.'
                        ),
                        (
                            'GET /recursos/{pk}/foto/ é público (AllowAny): serve o arquivo via '
                            'proxy da API; o bucket S3 permanece privado. Upload e remoção da '
                            'foto exigem cadastrar (POST/DELETE no mesmo path ou campo foto no '
                            'POST de criação do recurso).'
                        ),
                        (
                            'Consulta de empréstimos sem operar (L1 do módulo): empréstimos em '
                            'que o usuário é o solicitante, incluindo o histórico concluído, e '
                            'empréstimos com solicitação de troca pendente recebida. O filtro '
                            'ativo apenas reduz esse conjunto autorizado.'
                        ),
                        (
                            'O titular pessoal de um empréstimo aberto pode consultar servidores '
                            'elegíveis em solicitantes-elegiveis para os próprios recursos, mesmo '
                            'sem operar. A consulta exclui o próprio titular e não amplia acesso '
                            'para recursos de terceiros.'
                        ),
                    ],
                },
                {
                    'titulo': 'Elegibilidade do solicitante (quem pode receber o recurso)',
                    'introducao': (
                        'Independente de quem opera o balcão. Avaliada em ordem em '
                        'EmprestimoHelpers.solicitante_pode_retirar_recurso:'
                    ),
                    'itens': [
                        {
                            'ordem': 1,
                            'destaque': 'retirada_irrestrita',
                            'texto': (
                                'No payload do solicitante: qualquer recurso (chave, mídia ou '
                                'material didático).'
                            ),
                        },
                        {
                            'ordem': 2,
                            'destaque': 'Servidor ativo',
                            'texto': (
                                'Servidor ativo pode retirar qualquer recurso (chave, mídia ou '
                                'material didático), sem autorização explícita.'
                            ),
                        },
                        {
                            'ordem': 3,
                            'destaque': 'Terceirizado ativo',
                            'texto': (
                                'Terceirizado ativo pode retirar qualquer chave. Não vale para '
                                'mídia ou material didático (precisa Autorizacao ou '
                                'retirada_irrestrita).'
                            ),
                        },
                        {
                            'ordem': 4,
                            'destaque': 'SalaSetor',
                            'texto': (
                                'Solicitante com vínculo setorial ativo em setor ligado à sala da '
                                'chave: pode retirar chave dessa sala.'
                            ),
                        },
                        {
                            'ordem': 5,
                            'destaque': 'Autorizacao vigente',
                            'texto': (
                                'Autorização não revogada, dentro do período, no recurso ou na '
                                'sala do recurso. Autorização por sala cobre recursos futuros da '
                                'mesma sala.'
                            ),
                        },
                    ],
                    'observacoes': [
                        'Se nenhuma regra passar, o solicitante não pode receber aquele recurso.',
                        (
                            'retirada_irrestrita, servidor/terceirizado, SalaSetor e autorização '
                            'definem quem recebe; operar define quem registra a operação. Um '
                            'guarda com operar ainda só libera o recurso se o solicitante for '
                            'elegível.'
                        ),
                    ],
                },
                {
                    'titulo': 'Solicitação pessoal de troca de titular',
                    'paragrafos': [
                        (
                            'O titular pessoal pode convidar outro servidor ativo e elegível para '
                            'assumir todos os itens ainda abertos do empréstimo.'
                        ),
                        (
                            'Somente o destinatário aceita ou recusa; somente o solicitante '
                            'cancela. Aceite, recusa e cancelamento encerram a solicitação, e o '
                            'aceite cria e vincula o novo empréstimo.'
                        ),
                    ],
                },
                {
                    'titulo': 'Relação com níveis Cortex (orientação típica)',
                    'itens': [
                        {
                            'destaque': 'L1 (EDITAR_EU)',
                            'texto': (
                                'Em geral sem capacidades; só consulta empréstimos ativos '
                                'próprios; pode ser solicitante se tiver autorização, SalaSetor, '
                                'perfil de servidor/terceirizado (conforme o tipo do recurso) ou '
                                'retirada_irrestrita.'
                            ),
                        },
                        {
                            'destaque': 'L2 (LER_TUDO)',
                            'texto': 'Tipicamente operar (guardas/auxiliares).',
                        },
                        {
                            'destaque': 'L3 (EDITAR_TUDO)',
                            'texto': (
                                'Tipicamente autorizar/cadastrar conforme a função; admin e '
                                'superuser têm acesso total às quatro capacidades.'
                            ),
                        },
                    ],
                    'paragrafos': [
                        (
                            'Os níveis Cortex não substituem as flags de Infraestrutura: a '
                            'checagem nas views usa usuario_pode_operar, usuario_pode_cadastrar '
                            'e usuario_pode_autorizar_infraestrutura.'
                        ),
                    ],
                },
            ],
            'capacidades': capacidades,
            'regras_automaticas': regras_automaticas,
            'exemplos': [
                {
                    'perfil': 'Aluno sem vínculo setorial nem autorização',
                    'capacidades': {
                        'operar': False,
                        'cadastrar': False,
                        'autorizar': False,
                        'retirada_irrestrita': False,
                    },
                    'pode': [
                        'consultar empréstimos pendentes e concluídos no próprio nome',
                        'listar blocos, salas e recursos (somente leitura)',
                        'solicitar troca de titular dos próprios empréstimos ativos',
                    ],
                    'nao_pode': [
                        'receber chave/recurso (não elegível)',
                        'registrar empréstimos de terceiros',
                        'cadastrar estrutura',
                        'conceder autorizações',
                        'ver histórico de empréstimos concluídos',
                    ],
                },
                {
                    'perfil': 'Guarda com função só operar',
                    'capacidades': {
                        'operar': True,
                        'cadastrar': False,
                        'autorizar': False,
                        'retirada_irrestrita': False,
                    },
                    'pode': [
                        'emprestar, devolver e trocar titular (se o solicitante for elegível)',
                        'consultar empréstimos com filtros amplos',
                    ],
                    'nao_pode': [
                        'cadastrar blocos, salas ou recursos',
                        'conceder ou revogar autorizações',
                        'retirar recurso no próprio nome só por ter operar (precisa elegibilidade)',
                    ],
                },
                {
                    'perfil': 'Terceirizado ativo',
                    'capacidades': {
                        'operar': False,
                        'cadastrar': False,
                        'autorizar': False,
                        'retirada_irrestrita': False,
                    },
                    'pode': [
                        'receber qualquer chave como solicitante (regra automática por perfil)',
                        'consultar empréstimos pendentes e concluídos no próprio nome',
                    ],
                    'nao_pode': [
                        'receber mídia ou material didático só por ser terceirizado '
                        '(precisa autorização ou retirada_irrestrita)',
                        'operar o balcão',
                        'cadastrar ou autorizar',
                    ],
                },
                {
                    'perfil': 'Servidor ativo (sem autorização explícita)',
                    'capacidades': {
                        'operar': False,
                        'cadastrar': False,
                        'autorizar': False,
                        'retirada_irrestrita': False,
                    },
                    'pode': [
                        'receber qualquer recurso (chave, mídia ou material didático) como solicitante',
                        'solicitar troca de titular dos próprios empréstimos ativos',
                    ],
                    'nao_pode': [
                        'operar o balcão só por ser servidor',
                        'cadastrar ou autorizar',
                    ],
                },
                {
                    'perfil': 'Usuário com vínculo no setor da sala (sem perfil servidor/terceirizado)',
                    'capacidades': {
                        'operar': False,
                        'cadastrar': False,
                        'autorizar': False,
                        'retirada_irrestrita': False,
                    },
                    'pode': [
                        'receber chave da sala cujo setor está em SalaSetor e no seu SetorVinculo',
                    ],
                    'nao_pode': [
                        'receber chave de sala de outro setor sem autorização',
                        'receber mídia/material didático só pelo vínculo setorial',
                    ],
                },
                {
                    'perfil': 'Coordenador com função completa',
                    'capacidades': {
                        'operar': True,
                        'cadastrar': True,
                        'autorizar': True,
                        'retirada_irrestrita': True,
                    },
                    'pode': [
                        'operar empréstimos',
                        'cadastrar estrutura física',
                        'conceder e revogar autorizações',
                        'receber qualquer recurso como solicitante (retirada_irrestrita)',
                    ],
                    'nao_pode': [],
                },
                {
                    'perfil': 'Administrador ou superusuário',
                    'capacidades': {
                        'operar': True,
                        'cadastrar': True,
                        'autorizar': True,
                        'retirada_irrestrita': True,
                    },
                    'pode': [
                        'todas as operações do módulo (bypass de acesso total na compilação)',
                    ],
                    'nao_pode': [],
                },
            ],
        }

    @classmethod
    def documentacao_transporte(cls) -> dict:
        return {
            'chave': 'transporte',
            'titulo': 'Transporte',
            'resumo': (
                'Gestão de rotas, execuções, visão do motorista, tickets, conferência de embarque, '
                'fila de espera, strikes e justificativas.'
            ),
            'texto': (
                'O módulo transporte controla o cadastro de percursos e rotas, as execuções '
                'datadas, os tickets e a conferência de embarque. L3 administra cadastros e '
                'execuções. Motoristas ativos e L3 consultam as rotas do dia. Alunos elegíveis '
                'reservam tickets. Conferentes (L3 ou colaborador servidor/terceirizado com '
                'conferir por função ou por usuário) operam as execuções do dia. O payload expõe '
                'gerenciar, motorista, reservar, conferir, visualizar_relatorio_alunos, '
                'bloqueado, faltas e bloqueios.'
            ),
            'secoes': [
                {
                    'titulo': 'Compilação (permissoes_transporte)',
                    'itens': [
                        {
                            'destaque': 'gerenciar',
                            'texto': (
                                'true apenas se is_staff, is_admin ou is_superuser (L3). Sem '
                                'usuário: gerenciar=false.'
                            ),
                        },
                        {
                            'destaque': 'motorista',
                            'texto': (
                                'true somente quando o usuário possui perfil Motorista ativo e '
                                'a própria conta de usuário está ativa. A visão das rotas do dia '
                                'também aceita L3 por meio da capacidade gerenciar.'
                            ),
                        },
                        {
                            'destaque': 'reservar',
                            'texto': (
                                'true para usuário e aluno ativos, com situação matriculado e '
                                'sem bloqueio no transporte (is_bloqueado=false).'
                            ),
                        },
                        {
                            'destaque': 'bloqueado',
                            'texto': (
                                'true quando o aluno possui três ou mais faltas ativas no transporte.'
                            ),
                        },
                        {
                            'destaque': 'faltas',
                            'texto': (
                                'quantidade de strikes ativos no ciclo atual '
                                '(ausências não justificadas).'
                            ),
                        },
                        {
                            'destaque': 'bloqueios',
                            'texto': (
                                'quantidade de vezes que o aluno entrou em bloqueio no transporte '
                                '(aluno.quantidade_bloqueios).'
                            ),
                        },
                        {
                            'destaque': 'conferir',
                            'texto': (
                                'true para L3 ou para servidor/terceirizado ativo com '
                                'PermissaoFuncaoTransporte.conferir na função do vínculo ativo '
                                'ou PermissaoUsuarioTransporte.conferir (OR). L2 sozinho não '
                                'abre o módulo de conferência.'
                            ),
                        },
                        {
                            'destaque': 'visualizar_relatorio_alunos',
                            'texto': (
                                'true para L3, para servidor/terceirizado ativo com vínculo '
                                'ativo de diretor, coordenador ou chefe, ou por permissão '
                                'direta do usuário. Chefe inclui Chefe de Gabinete. Não concede '
                                'acesso à conferência de embarque.'
                            ),
                        },
                        {
                            'destaque': 'Payload típico aluno',
                            'texto': (
                                '{"transporte": {"gerenciar": false, "motorista": false, '
                                '"reservar": true, "conferir": false, "bloqueado": false, '
                                '"visualizar_relatorio_alunos": false, "faltas": 0, '
                                '"bloqueios": 0}}'
                            ),
                        },
                        {
                            'destaque': 'Payload típico conferente',
                            'texto': (
                                '{"transporte": {"gerenciar": false, "motorista": false, '
                                '"reservar": false, "conferir": true, "bloqueado": false, '
                                '"visualizar_relatorio_alunos": false, "faltas": 0, '
                                '"bloqueios": 0}}'
                            ),
                        },
                    ],
                },
                {
                    'titulo': 'API administrativa de percursos e rotas',
                    'paragrafos': [
                        (
                            'Todas as operações (GET listagem/detalhe, POST criar, PATCH, '
                            'desativar e reativar) usam IsAdminMixin. Não há leitura para L1/L2.'
                        ),
                        (
                            'Bases: /cortex/transporte/percursos/ e /cortex/transporte/rotas/.'
                        ),
                    ],
                },
                {
                    'titulo': 'Execuções, tickets e conferência',
                    'paragrafos': [
                        (
                            'L3 cria execuções, abre/fecha reservas e cancela somente antes do '
                            'embarque. Conferentes listam execuções do dia (ABERTA, FECHADA, '
                            'EM_EMBARQUE, EMBARCADO, INICIADA e FINALIZADA; sem CANCELADA), '
                            'inclusive fim de semana '
                            'se houver execução. Por ID, CANCELADA é 404; EMBARCADO (e estados '
                            'posteriores da viagem) segue para '
                            'consulta da execução e replay de finalizar conferência (iniciar de novo retorna 400). '
                            'A primeira finalização grava embarcado_em e o usuário autenticado em conferencia_finalizada_por. '
                            'O GET execucoes-rotas/historico/ (listagem, percursos e detalhe) lista só viagens FINALIZADA '
                            'com rota_finalizada_em, para quem tem conferir. '
                            'O monitoramento inicia só depois de T-30 '
                            '(now > data_hora_saida − 30 min); L3 obedece a mesma data e janela. '
                            'O campo pode_monitorar indica se o botão de iniciar deve aparecer. '
                            'Após EM_EMBARQUE, operam a chamada de tickets e a entrada por CPF. '
                            'QR Code permanece L3.'
                        ),
                        (
                            'A conferência é colaborativa: marcação incremental por ticket '
                            '(embarcar, desfazer presença, ausentar, desfazer ausência), '
                            'fechar 1ª/2ª chamada e restantes-faltaram; GET reservas devolve '
                            'snapshot para poll (~2s). Strikes de ausência na 2ª só ao finalizar. '
                            'Finalizar a conferência não altera quem ficou EM_ESPERA. '
                            'CPF: um por POST {cpf}; validar consulta sem gravar (400 fora da fase CPF). '
                            'EM_ESPERA → CONTEMPLADO + EntradaSemTicket; AUSENTE → EMBARCADO sem entrada. '
                            'Três strikes ativos não bloqueiam walk-in. L3 marcar-ausente em EM_EMBARQUE: 400.'
                        ),
                        (
                            'Reserva, entrada e saída da fila e cancelamento pelo aluno funcionam '
                            'somente em datas operacionais, da abertura configurada pelo administrador na rota até '
                            'exatamente 30 minutos antes da saída.'
                        ),
                        (
                            'Reservas confirmadas e fila priorizam alunos com '
                            'Usuario.deficiencia preenchido e preservam a ordem de solicitação '
                            'dentro dos grupos PcD e não PcD, sem retirar vagas confirmadas. '
                            'Nas listagens da conferência (reservas e validar CPF), '
                            'aluno.tem_deficiencia indica só se o cadastro tem deficiência; '
                            'o tipo clínico não é enviado.'
                        ),
                        (
                            'O payload posicao contém tipo, atual e total. Em RESERVA, o total '
                            'é a capacidade da execução; em ESPERA, é a quantidade aguardando. '
                            'O campo posicao_fila permanece disponível apenas para a espera.'
                        ),
                        (
                            'O aluno bloqueado pode enviar justificativa cobrindo todos os '
                            'strikes ativos via POST /cortex/transporte/bloqueios/justificativas/.'
                        ),
                    ],
                },
                {
                    'titulo': 'Bloqueios e justificativas (TI)',
                    'paragrafos': [
                        (
                            'L3 lista alunos bloqueados em GET /cortex/transporte/bloqueios/ '
                            'com filtros busca, curso_id, tem_justificativa e paginacao.'
                        ),
                        (
                            'O detalhe GET /cortex/transporte/bloqueios/<aluno_pk>/ expõe '
                            'ausencias, bloqueios (historico), deficiencia, ultimo_login e '
                            'justificativa_pendente com itens_ausencia (envio, data_ausencia, '
                            'horario e texto por ausencia).'
                        ),
                        (
                            'A analise usa POST /cortex/transporte/justificativas/<pk>/aprovar/ '
                            'ou /rejeitar/. Aprovar justifica todos os strikes cobertos e '
                            'desbloqueia o aluno quando nao restarem faltas ativas.'
                        ),
                    ],
                },
                {
                    'titulo': 'API de consulta do motorista (RF013)',
                    'paragrafos': [
                        (
                            'Todos os motoristas ativos visualizam todas as rotas e percursos ativos '
                            'programados para o dia, em ordem de horário.'
                        ),
                        (
                            'A consulta não altera dados e expõe a execução do dia, o estado das '
                            'reservas e a quantidade real de vagas ocupadas por tickets.'
                        ),
                        'Base: /cortex/transporte/motorista/rotas-do-dia/.',
                    ],
                },
            ],
            'capacidades': [
                {
                    'codigo': 'gerenciar',
                    'nome': 'Gerenciar',
                    'quem_usa': 'TI / administradores',
                    'pode': (
                        'Listar, criar, editar, desativar e reativar percursos e rotas.'
                    ),
                    'nao_sem_capacidade': 'Acessar qualquer endpoint de percursos ou rotas.',
                    'descricao': (
                        'Acesso completo ao CRUD de percursos e rotas. Correspondente ao perfil TI '
                        'do MeuIF-Transporte (RF016 e RF017).'
                    ),
                },
                {
                    'codigo': 'motorista',
                    'nome': 'Motorista',
                    'quem_usa': 'Motoristas ativos',
                    'pode': (
                        'Ver todas as rotas ativas programadas para o dia.'
                    ),
                    'nao_sem_capacidade': 'Acessar a visão operacional de rotas do dia.',
                    'descricao': (
                        'Acesso à primeira tela da visão do motorista do MeuIF-Transporte (RF013).'
                    ),
                },
                {
                    'codigo': 'reservar',
                    'nome': 'Reservar ticket',
                    'quem_usa': 'Alunos ativos e matriculados',
                    'pode': 'Reservar ticket, entrar na fila e consultar recursos próprios.',
                    'nao_sem_capacidade': 'Criar novos tickets ou entrar em novas filas.',
                    'descricao': (
                        'Fica indisponível quando o aluno está bloqueado no transporte.'
                    ),
                },
                {
                    'codigo': 'conferir',
                    'nome': 'Conferir embarque',
                    'quem_usa': (
                        'L3 ou colaborador (servidor ou terceirizado) com conferir por função '
                        'ou por usuário'
                    ),
                    'pode': (
                        'Listar execuções do dia e, após iniciar o monitoramento, operar a '
                        'chamada de tickets e a entrada por CPF dessa execução.'
                    ),
                    'nao_sem_capacidade': (
                        'Acessar a conferência, iniciar embarque ou finalizar a conferência pelo fluxo '
                        'do conferente.'
                    ),
                    'descricao': (
                        'Não amplia cadastro nem listagens globais de tickets, strikes ou '
                        'justificativas e não libera o relatório de alunos.'
                    ),
                },
                {
                    'codigo': 'visualizar_relatorio_alunos',
                    'nome': 'Visualizar relatório de alunos',
                    'quem_usa': (
                        'L3, diretores, coordenadores e chefes, inclusive Chefe de Gabinete'
                    ),
                    'pode': (
                        'Consultar o dashboard global e os detalhes por categoria do relatório '
                        'de alunos em transporte.'
                    ),
                    'nao_sem_capacidade': (
                        'Acessar o dashboard ou os detalhes do relatório de alunos.'
                    ),
                    'descricao': (
                        'Capacidade exclusivamente de leitura. Não permite conferir embarques, '
                        'operar execuções ou administrar rotas.'
                    ),
                },
            ],
            'exemplos': [
                {
                    'perfil': 'Aluno ativo e matriculado sem bloqueio no transporte',
                    'capacidades': {
                        'gerenciar': False,
                        'motorista': False,
                        'reservar': True,
                        'conferir': False,
                        'visualizar_relatorio_alunos': False,
                        'bloqueado': False,
                        'faltas': 0,
                        'bloqueios': 0,
                    },
                    'pode': [
                        'consultar execuções abertas',
                        'reservar ticket e entrar na fila de espera',
                        'consultar e cancelar os próprios tickets dentro do prazo',
                    ],
                    'nao_pode': [
                        'listar ou cadastrar percursos e rotas',
                        'conferir embarque',
                    ],
                },
                {
                    'perfil': 'Conferente (servidor ou terceirizado com função ou permissão no usuário)',
                    'capacidades': {
                        'gerenciar': False,
                        'motorista': False,
                        'reservar': False,
                        'conferir': True,
                        'visualizar_relatorio_alunos': False,
                        'bloqueado': False,
                        'faltas': 0,
                        'bloqueios': 0,
                    },
                    'pode': [
                        'listar execuções do dia',
                        'iniciar embarque somente depois de T-30',
                        'operar a chamada de tickets e a entrada por CPF da execução monitorada',
                    ],
                    'nao_pode': [
                        'cadastrar percursos e rotas',
                        'listar tickets de outras execuções ou datas',
                    ],
                },
                {
                    'perfil': 'TI (staff, admin ou superusuário)',
                    'capacidades': {
                        'gerenciar': True,
                        'motorista': False,
                        'reservar': False,
                        'conferir': True,
                        'visualizar_relatorio_alunos': True,
                        'bloqueado': False,
                        'faltas': 0,
                        'bloqueios': 0,
                    },
                    'pode': [
                        'cadastrar, editar, desativar e reativar percursos e rotas',
                        'criar execuções, abrir/fechar reservas e cancelar',
                        'conferir embarque',
                        'listar bloqueios, analisar justificativas e aprovar ou rejeitar ausencias',
                        'ver o menu Transporte no frontend',
                    ],
                    'nao_pode': [],
                },
                {
                    'perfil': 'Diretor, coordenador ou chefe com vínculo ativo',
                    'capacidades': {
                        'gerenciar': False,
                        'motorista': False,
                        'reservar': False,
                        'conferir': False,
                        'visualizar_relatorio_alunos': True,
                        'bloqueado': False,
                        'faltas': 0,
                        'bloqueios': 0,
                    },
                    'pode': [
                        'consultar o dashboard global do relatório de alunos',
                        'consultar os detalhes por categoria',
                    ],
                    'nao_pode': [
                        'conferir embarque sem a capacidade conferir',
                        'administrar percursos, rotas ou execuções',
                    ],
                },
                {
                    'perfil': 'Motorista ativo',
                    'capacidades': {
                        'gerenciar': False,
                        'motorista': True,
                        'reservar': False,
                        'conferir': False,
                        'visualizar_relatorio_alunos': False,
                        'bloqueado': False,
                        'faltas': 0,
                        'bloqueios': 0,
                    },
                    'pode': [
                        'ver todas as rotas do dia',
                    ],
                    'nao_pode': [
                        'cadastrar ou editar percursos e rotas',
                        'iniciar ou finalizar rotas por esta entrega',
                    ],
                },
            ],
        }

    @classmethod
    def documentacao_acesso_campus(cls) -> dict:
        return {
            'chave': 'acesso_campus',
            'titulo': 'Acesso ao campus',
            'resumo': (
                'Aluno do Ensino Médio pede entrada ou saída (tipos-base) com comprovante; '
                'a gestão autoriza alunos em qualquer tipo cadastrado (Entrada no campus e Saída do campus '
                'são tipos-base; demais tipos só no Django Admin) e avalia os pedidos. '
                'A portaria fica para um corte seguinte.'
            ),
            'capacidades': [
                {
                    'codigo': 'solicitar',
                    'nome': 'Solicitar',
                    'quem_usa': 'Aluno do Ensino Médio',
                    'pode': (
                        'Pedir entrada ou saída do campus (com comprovante obrigatório) e '
                        'listar e detalhar os próprios pedidos e as autorizações da gestão para ele.'
                    ),
                    'nao_sem_capacidade': (
                        'Criar pedido. Consultar os próprios pedidos não exige a capacidade.'
                    ),
                    'descricao': (
                        'Automática para o aluno elegível: usuário e aluno ativos, matriculado e com '
                        'vínculo ativo em curso ativo de Ensino Médio (Curso.nivel_ensino).'
                    ),
                },
                {
                    'codigo': 'analisar_solicitacoes',
                    'nome': 'Analisar solicitações',
                    'quem_usa': (
                        'Direção de ensino, chefias de departamento de ensino, '
                        'coordenação de disciplina e das áreas de Natureza, Humanas e Letras'
                    ),
                    'pode': (
                        'Listar alunos e turmas elegíveis, autorizar um ou vários alunos, '
                        'autorizar uma turma, listar, detalhar, aceitar e recusar.'
                    ),
                    'nao_sem_capacidade': 'Operar a fila da gestão de acesso ao campus.',
                    'descricao': (
                        'L3 recebe a capacidade. Só o responsável pelo setor analisa: '
                        'os cinco papéis, qualquer Ensino Médio; o responsável do setor do curso, só esse curso.'
                    ),
                },
            ],
            'secoes': [
                {
                    'titulo': 'Compilação (permissoes_acesso_campus)',
                    'itens': [
                        {'destaque': 'L3 (EDITAR_TUDO)', 'texto': 'Recebe todas as capacidades.'},
                        {
                            'destaque': 'Cinco papéis',
                            'texto': 'analisar_solicitacoes só se o vínculo for o responsável pelo setor.',
                        },
                        {
                            'destaque': 'Aluno de Ensino Médio',
                            'texto': 'solicitar é concedido automaticamente enquanto o aluno for elegível.',
                        },
                    ],
                },
            ],
            'exemplos': [
                {
                    'perfil': 'Aluno do Ensino Médio',
                    'capacidades': {
                        'solicitar': True,
                        'analisar_solicitacoes': False,
                        'operar_portaria': False,
                        'visualizar_historico': False,
                    },
                    'pode': ['pedir entrada ou saída', 'acompanhar os próprios pedidos e autorizações'],
                    'nao_pode': ['avaliar pedidos', 'ver pedidos de outros alunos'],
                },
                {
                    'perfil': 'Diretor(a) de Ensino',
                    'capacidades': {
                        'solicitar': False,
                        'analisar_solicitacoes': True,
                        'operar_portaria': False,
                        'visualizar_historico': False,
                    },
                    'pode': ['autorizar e avaliar solicitações de qualquer Ensino Médio'],
                    'nao_pode': ['registrar a portaria', 'criar o pedido no lugar do aluno'],
                },
            ],
        }
