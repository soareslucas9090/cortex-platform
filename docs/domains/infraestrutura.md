# Diretrizes do Domínio: Infraestrutura

Este arquivo contém as regras, modelos e convenções específicas para o domínio **Infraestrutura** do projeto Cortex.

## Visão Geral do Domínio

O módulo **Infraestrutura** substitui o Chameco legado (levantamento anteriormente chamado Sigec). Está **implementado e operacional** na v1: cadastro de blocos, salas, recursos, autorizações, empréstimos multi-item e importação assíncrona via Celery.

- **Foco v1:** operação do guarda (retirada, devolução, consulta, troca de titular) e solicitação pessoal assíncrona de troca.
- **Reservas:** fazem parte do domínio de negócio, mas **não existem** no código (sem app `reservas`); não implementar na v1.
- **Não criar** módulo ou pasta `Sigec`; o agregador canônico é `Infraestrutura/` na raiz do projeto (ADR-001).

Referências complementares (não substituem este arquivo para agentes):

- [Schema consolidado](../schema/infraestrutura.md)
- [ADR-002: Permissões Cortex por Nível](../decisions/ADR-002-permissoes-cortex-niveis.md)
- [Importação de Infraestrutura (schema)](../schema/importacao-infraestrutura.md)
- [Importação de Infraestrutura (OpenAPI)](../api/importacao-infraestrutura-openapi.md)

### Dependências de outros domínios

| Domínio | Uso |
| ------- | --- |
| **Identidade** | `Usuario` (solicitante, responsável, beneficiário, concedente); `usuario_coletivo` e pool coletivo; `permissoes_infraestrutura()` |
| **Organizacional** | `Setor`, `Funcao`, `SetorVinculo` (retirada automática de chave por `SalaSetor`; capacidades via `PermissaoFuncaoInfraestrutura`) |
| **PessoasInstitucionais** | Perfis `Servidor` e `Terceirizado` nas regras automáticas de retirada |
| **Acadêmico** | Perfil `Aluno` (retirada só com autorização ou `retirada_irrestrita`) |

### Modelos e Relacionamentos

- **Bloco** → **Sala** (1:N).
- **Sala** ↔ **Setor** via **SalaSetor** (M:N; unicidade `sala` + `setor`).
- **Recurso** (código de negócio único; tipos chave / mídia / material didático).
- **Emprestimo** + **ItemEmprestimo** (multi-item; devolução parcial; encerramento quando todos os itens têm `devolvido_em`).
- **SolicitacaoTrocaTitular** (pedido pessoal por item, com aceite/recusa/cancelamento e vínculo ao novo empréstimo).
- **Autorizacao** (beneficiário; alvo XOR `sala` ou `recurso`; vigência e revogação).
- **PermissaoFuncaoInfraestrutura** / **PermissaoUsuarioInfraestrutura** (capacidades do módulo; **sem HTTP** — admin Django e compilação em login).
- **ImportacaoLote** (carga assíncrona; status e progresso).

Usuários não são espelhados localmente: sempre FK para `Identidade.usuarios.Usuario`.

### Estrutura de Apps

```text
Infraestrutura/
├── __init__.py
├── urls.py
├── blocos/           # Bloco
├── salas/            # Sala, SalaSetor
├── recursos/         # Recurso (+ foto S3)
├── autorizacoes/     # Autorizacao
├── emprestimos/      # Emprestimo, ItemEmprestimo, SolicitacaoTrocaTitular
├── relatorios_emprestimos/  # RelatorioEmprestimos (objeto sem tabela; PDF sob demanda)
├── permissoes/       # PermissaoFuncaoInfraestrutura, PermissaoUsuarioInfraestrutura (sem urls)
└── importacoes/      # ImportacaoLote + tasks Celery
```

---

## Prefixo HTTP

Todas as rotas públicas do módulo ficam sob:

**`/cortex/infraestrutura/`**

(montagem em `Cortex/urls.py` → `Infraestrutura.urls`).

---

## Permissões: L1–L3 × capacidades do módulo

Dois eixos **independentes** (ver ADR-002):

### Níveis Cortex (Identidade)

Condicionam **escopo de leitura** em empréstimos e o papel típico do usuário:

| Nível | Empréstimos (sem `operar`) |
| ----- | --------------------------- |
| **L1** | Lista e detalhe de empréstimos em que é **solicitante**, pendentes ou concluídos, e daqueles com solicitação de troca pendente em que é **destinatário**; a listagem aceita o filtro `ativo` |
| **L2+** | Mesmo escopo restrito **até** receber capacidade `operar` |

Quem tem **`operar`** (ou `is_admin` / superuser) consulta empréstimos abertos e encerrados com filtros amplos. Sem `operar`, `ativo=true` limita os registros autorizados aos pendentes, `ativo=false` aos concluídos e a ausência do parâmetro retorna ambos.

### Capacidades Infraestrutura (`user.permissoes['infraestrutura']`)

Compiladas em `UsuarioPermissions.permissoes_infraestrutura()` — **união OR** entre:

1. Flags em `PermissaoFuncaoInfraestrutura` das **funções** dos vínculos ativos (`SetorVinculo` com setor e função ativos).
2. Flags em `PermissaoUsuarioInfraestrutura` (OneToOne com usuário), para exceções (ex.: guarita).

| Capacidade | Libera (views) |
| ---------- | ---------------- |
| `operar` | POST empréstimo, devolução, troca de titular; consulta administrativa em `solicitantes-elegiveis` / `responsaveis-elegiveis` |
| `cadastrar` | CRUD blocos, salas, salas-setores, recursos, fotos; importação em lote |
| `autorizar` | Listar, conceder, editar, revogar e reativar autorizações |
| `retirada_irrestrita` | Solicitante pode retirar **qualquer** recurso (regra de elegibilidade, não substitui `operar` na guarita) |

`is_admin` e `is_superuser` recebem **todas** as capacidades via `usuario_tem_acesso_total_infraestrutura()` (`Infraestrutura/permissoes/access.py`).

**Manutenção:** alterar regra de permissão exige atualizar `documentacao_infraestrutura()` em `Identidade/usuarios/documentacao.py` no mesmo PR (ADR-002).

Catálogos físicos (blocos, salas, recursos): **GET autenticado** (`IsAuthenticatedMixin`). Escrita exige mixin de capacidade correspondente.

---

## Regras de negócio essenciais

### Retirada automática vs `Autorizacao`

Ordem de elegibilidade do solicitante (`EmprestimoHelpers.solicitante_pode_retirar_recurso`):

1. Capacidade compilada **`retirada_irrestrita`**
2. **Servidor** ativo → qualquer tipo de recurso
3. Se recurso tipo **chave**:
   - **Terceirizado** ativo → chaves em geral
   - Vínculo ativo em **setor** ligado à sala via **SalaSetor** → chaves daquela sala
4. Caso contrário → **`Autorizacao` vigente** (por recurso ou por sala abrangendo o recurso)

Alunos e demais perfis caem no passo 4 salvo `retirada_irrestrita`.

Implementação de autorização vigente: `EmprestimoHelpers._usuario_tem_autorizacao_vigente` (considera revogação e datas).

### Autorizações

- Alvo **XOR**: exatamente um de `sala_id` ou `recurso_id` (`AutorizacaoRules.validar_alvo_xor` e constraint `autorizacao_alvo_xor`).
- **Permanente:** `data_fim` nula; **temporária:** `data_fim` ≥ `data_inicio` (validado com `timezone.localdate()` e constraint `autorizacao_periodo_valido`).
- Beneficiário deve estar ativo e **não** pode ser conta coletiva (`usuario_coletivo`).
- Autorização por **sala** vale para todos os recursos da sala, inclusive os adicionados posteriormente (avaliação em runtime).
- **Edição (`PATCH`):** permite alterar alvo (mantendo XOR), período e observação, bloqueando autorizações revogadas ou já expiradas e impedindo sobreposição com outra autorização não revogada.
- **Revogação:** preenche `revogado_em` e `revogador` (constraint `autorizacao_revogacao_consistente`); endpoint `POST .../revogar/`. Reativação (`POST .../reativar/`) bloqueia autorizações já expiradas ou com sobreposição vigente.
- **Listagem:** suporta `sala_id` (sala direta ou sala do recurso), `tipo_recurso` (inclui autorizações de sala inteira `recurso IS NULL`; valor inválido é ignorado), `busca` (nome, CPF quando numérico, sala direta/do recurso, código e descrição do recurso) e `ordenacao` (`sala`, `beneficiario`, `curso`, `recurso`, `data_fim` e `-`, nulos no final, `id` como desempate; valor inválido é ignorado mantendo a ordenação padrão).
- Conceder/editar/revogar/reativar exige capacidade **`autorizar`**.

### Empréstimos

- **Multi-item** em um único `Emprestimo`; cada `ItemEmprestimo` devolve separadamente.
- Constraint: no máximo **um item aberto** por recurso (`emprestimos_item_recurso_unico_aberto`).
- **Solicitante:** usuário ativo, não coletivo.
- **Responsável:** quem registra a entrega na retirada.
  - Conta **não coletiva:** responsável = usuário autenticado (não informar outro).
  - Conta **`usuario_coletivo`:** obrigatório `responsavel_id` do pool (`Identidade` + `GET .../emprestimos/responsaveis-elegiveis/`).
- **Origem coletiva congelada:** `Emprestimo.origem_conta_coletiva` recebe `guarita`
  ou `codis` exclusivamente a partir da conta autenticada; operações de contas comuns
  recebem `null`. O campo é somente leitura na API e não muda se o tipo da conta for
  alterado posteriormente.
- **Escopo por origem:** contas coletivas listam, consultam e operam somente empréstimos
  da própria origem. Administradores e superusuários veem todas as origens; operadores
  não coletivos e usuários comuns preservam o escopo anterior.
- **Legados:** registros anteriores ao campo permanecem com origem `null`, pois
  `solicitante` e `responsavel` não identificam com segurança a conta coletiva que
  realizou a operação. Eles ficam ocultos para guarita/CODIS e seguem visíveis conforme
  as regras anteriores para administradores, operadores comuns e solicitantes.
- Conta coletiva **não** pode ser solicitante nem responsável (`UsuarioRules` / `EmprestimoRules`).
- **Troca de titular:** recebe um `item_id`, exige novo solicitante diferente do titular atual, devolve somente esse item e abre novo empréstimo com o recurso selecionado (sem vínculo entre os registros na troca administrativa). Os demais itens permanecem no empréstimo original.
- **Solicitação de troca:** o titular pessoal seleciona um item e convida outro servidor ativo e elegível para aquele recurso; somente o destinatário aceita/recusa e somente o solicitante cancela. O aceite vincula a solicitação ao novo empréstimo.
- No aceite pessoal, apenas o `solicitante` muda: o novo empréstimo preserva o `responsavel` que registrou a entrega e a `origem_conta_coletiva` do empréstimo anterior, mantendo a devolução no escopo da guarita ou CODIS de origem.
- Recursos diferentes do mesmo empréstimo podem ter solicitações pendentes simultâneas, mas cada item pode ter no máximo uma pendência. Devolução ou troca administrativa do item cancela sua solicitação pendente.
- Solicitações legadas sem item associado preservam o comportamento anterior de abranger todos os itens abertos.
- Enquanto estiver pendente, a solicitação concede ao destinatário visibilidade do empréstimo original. Recusa ou cancelamento removem esse acesso; no aceite, o original deixa de aparecer e o novo empréstimo passa a ser próprio do destinatário.
- A listagem prioriza, antes da paginação: solicitação pendente relacionada ao usuário, empréstimo aberto, retirada mais recente e ID como desempate estável.
- Na seleção do destinatário, uma conta pessoal pode usar `solicitantes-elegiveis` somente para recursos abertos de empréstimo próprio; nesse caso são retornados apenas servidores ativos, excluindo o próprio usuário.
- **Atraso UI:** empréstimo ativo há mais de 24 h (`HORAS_ALERTA_ATRASO`).
- **Consulta antes da paginação:** a listagem aplica busca, filtros e ordenação somente
  depois do escopo autorizado. Datas e horários usam `America/Sao_Paulo`; intervalos
  com hora inicial maior que a final são inválidos. Em empréstimos ainda abertos,
  busca e filtros por recurso, sala e tipo consideram somente itens não devolvidos;
  em concluídos, consideram todo o histórico.
- **Ordenação da consulta:** sem parâmetro, preserva solicitação pendente relacionada,
  aberto, retirada mais recente e ID. Com ordenação explícita, preserva somente a
  prioridade da solicitação pendente e usa ID ascendente como desempate. Sala usa a
  menor chave normalizada bloco + sala; recurso usa o menor código normalizado com
  descrição como desempate; devolução usa o maior `devolvido_em` dos itens.

### Recursos

- Tipo **chave** exige `sala`; mídia e material didático: sala opcional.
- Desativação bloqueada se houver empréstimo aberto.
- Foto opcional; proxy `GET /recursos/{pk}/foto/` (AllowAny); upload via `cadastrar`.

### Importação assíncrona

- Model **`ImportacaoLote`**: no máximo **um** lote `EM_ANDAMENTO` por instância (constraint).
- Processamento em **`Infraestrutura/importacoes/tasks.py`** (Celery).
- Endpoints sob `importacao/` exigem **`cadastrar`**.
- Formato e colunas: [importacao-infraestrutura.md](../schema/importacao-infraestrutura.md) e [importacao-infraestrutura-openapi.md](../api/importacao-infraestrutura-openapi.md).

---

## Endpoints principais

Paths relativos ao prefixo `/cortex/infraestrutura/`.

### Blocos

| Método | Path |
| ------ | ---- |
| GET, POST | `blocos/` |
| GET, PATCH | `blocos/{pk}/` |
| POST | `blocos/{pk}/desativar/`, `blocos/{pk}/reativar/` |

### Salas e vínculos sala–setor

| Método | Path |
| ------ | ---- |
| GET, POST | `salas/` |
| GET, PATCH | `salas/{pk}/` |
| POST | `salas/{pk}/desativar/`, `salas/{pk}/reativar/` |
| GET, POST | `salas-setores/` |
| DELETE | `salas-setores/{pk}/` |

### Recursos

| Método | Path |
| ------ | ---- |
| GET, POST | `recursos/` |
| GET, PATCH | `recursos/{pk}/` |
| GET, POST, DELETE | `recursos/{pk}/foto/` |
| POST | `recursos/{pk}/desativar/`, `recursos/{pk}/reativar/` |

Na listagem de recursos, o filtro opcional `disponivel_para_emprestimo=true`
restringe o resultado a recursos ativos, sem avaria e sem item de empréstimo
em aberto. Sem esse filtro, a listagem permanece como catálogo administrativo
completo.

### Autorizações

| Método | Path |
| ------ | ---- |
| GET, POST | `autorizacoes/` |
| GET, PATCH | `autorizacoes/{pk}/` |
| POST | `autorizacoes/{pk}/revogar/`, `autorizacoes/{pk}/reativar/` |

### Empréstimos

| Método | Path |
| ------ | ---- |
| GET | `emprestimos/solicitantes-elegiveis/` |
| GET | `emprestimos/responsaveis-elegiveis/` |
| GET, POST | `emprestimos/` |
| GET | `emprestimos/{pk}/` |
| POST | `emprestimos/{pk}/devolver/` |
| POST | `emprestimos/{pk}/trocar-titular/` |
| POST | `emprestimos/{pk}/solicitacoes-troca/` |
| GET | `solicitacoes-troca/` |
| POST | `solicitacoes-troca/{pk}/aceitar/`, `solicitacoes-troca/{pk}/recusar/`, `solicitacoes-troca/{pk}/cancelar/` |
| GET | `emprestimos/relatorio/pdf/` |
| GET | `emprestimos/relatorio/pessoas/` |

O relatório PDF é gerado sob demanda, sem persistência e sem S3. Período obrigatório sobre
`retirada_em` em America/Sao_Paulo, diferença máxima de 30 dias. Filtros opcionais: solicitante,
responsável, tipo de recurso, sala e bloco; filtros de item restringem os itens impressos
(histórico, inclusive devolvidos). Quando sala e bloco vêm juntos, a sala deve pertencer ao
bloco. Limite de 3000 empréstimos por geração. Escopo de origem coletiva igual à listagem.
Capacidade `operar`. Parâmetro de query inválido retorna 400.

### Importação

| Método | Path |
| ------ | ---- |
| GET | `importacao/modelo/` |
| POST | `importacao/pre-visualizar/` |
| POST | `importacao/` |
| GET | `importacao/status/` |
| POST | `importacao/cancelar/` |
| GET | `importacao/historico/` |

---

## Camadas e arquivos de referência

| Assunto | Onde ler |
| ------- | -------- |
| Elegibilidade retirada | `Infraestrutura/emprestimos/helpers.py`, `rules.py` |
| Autorização XOR / vigência | `Infraestrutura/autorizacoes/rules.py`, `helpers.py` |
| Capacidades OR | `Infraestrutura/permissoes/helpers.py`, `Identidade/usuarios/permissions.py` |
| Mixins HTTP | `Infraestrutura/permissoes/access.py` |
| Importação | `Infraestrutura/importacoes/business.py`, `tasks.py`, `views.py` |

Fluxo padrão do projeto: **View → Business → Rules/Helpers**; `business.py` com try/except conforme [regras-do-projeto](../project/regras-do-projeto.md).

---

## O que NÃO fazer

- **Não** criar app `Sigec`, módulo paralelo ou duplicar `Usuario` localmente.
- **Não** implementar **reservas** ou app `reservas` sem marco de produto explícito.
- **Não** colocar flags de Infraestrutura em `Organizacional.funcoes.Funcao`; usar `PermissaoFuncaoInfraestrutura`.
- **Não** expor HTTP em `Infraestrutura/permissoes/`; configurar via Admin ou fluxo administrativo acordado.
- **Não** inventar endpoints ou prefixos fora de `urls.py` existentes.
- **Não** usar L3 Cortex como substituto de `operar` / `cadastrar` / `autorizar` (são capacidades separadas, salvo admin/superuser).
- **Não** permitir conta coletiva como solicitante ou responsável de empréstimo.
- **Não** copiar DER/PDF legado como fonte de verdade; o código e este doc prevalecem.
