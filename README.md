# ConectaDesk IA

Aplicação web de suporte interno da ConectaTech (organização fictícia), com um chat inteligente e acompanhamento de solicitações.

## Etapa atual

Esta versão inclui autenticação com Supabase Auth, chat inteligente, histórico e Central de Suporte:

- Cadastro com nome, e-mail e senha.
- Confirmação de cadastro por link usando `token_hash`.
- Login com e-mail e senha.
- Solicitação de recuperação de senha por link.
- Redefinição da senha após validação do link.
- Perfil de acesso (`user`, `attendant` ou `admin`).
- Proteção da área autenticada.
- Chat conectado à base de conhecimento no Supabase.
- Recuperação TF-IDF dos artigos ativos, respeitando as políticas RLS.
- Geração de respostas com Gemini e indicação da orientação utilizada.
- Resposta de contingência com o texto original do artigo quando a API Gemini falhar.
- Encaminhamento informativo quando não existe orientação suficientemente relacionada.
- Geração de Código do atendimento persistente no banco para cada pergunta enviada.
- Histórico pessoal com consulta das solicitações após novo login.
- Central de Suporte para os perfis `attendant` e `admin`.
- Assunção de solicitações, resumo de conversa com IA, troca de mensagens e conclusão do atendimento.
- Avaliação de 1 a 5 estrelas para orientações e atendimentos concluídos, com comentário opcional.
- Histórico das avaliações do próprio funcionário, com uma avaliação por protocolo.

A interface apresenta nomes simples: `Chat`, `Histórico`, `Central de Suporte` e `Solicitações Recebidas`. O papel técnico `attendant` aparece para o público como `Equipe de Suporte`.

## 1. Preparar o ambiente no Windows

Instale Python 3.12 ou superior e o Visual Studio Code.

Abra a pasta do projeto no VS Code e execute no terminal:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Se o PowerShell bloquear a ativação do ambiente, use o terminal CMD e execute:

```cmd
.venv\Scripts\activate.bat
```

## 2. Configurar o Supabase

1. Crie um projeto no Supabase.
2. Copie a URL do projeto e a chave publicável.
3. No SQL Editor, execute `database/schema.sql` (já realizado na configuração inicial).
4. Em `Authentication > Sign In / Providers > Email`, habilite Email, novos cadastros e confirmação de e-mail.
5. Em `Authentication > URL Configuration`, configure `Site URL` como `http://localhost:8501` e adicione `http://localhost:8501/**` em `Redirect URLs`.
6. Configure SMTP próprio para permitir envio aos seus destinatários e personalização dos modelos de e-mail. Consulte `docs/CONFIGURACAO_SUPABASE.md`.
7. Nos modelos `Confirm signup` e `Reset Password`, utilize `{{ .TokenHash }}` e os parâmetros `type=email` e `type=recovery`, conforme os exemplos da documentação do projeto.

Projetos Free criados a partir de 3 de junho de 2026 não podem editar modelos de e-mail enquanto usam o SMTP padrão do Supabase. O SMTP próprio pode ser configurado no plano Free.

## 3. Configurar as credenciais localmente

1. Dentro de `.streamlit`, copie `secrets.toml.example` para `secrets.toml`.
2. Preencha `SUPABASE_URL` e `SUPABASE_ANON_KEY`.
3. Mantenha `APP_BASE_URL = "http://localhost:8501"` nos testes locais.
4. Adicione `GEMINI_API_KEY` com sua chave criada no Google AI Studio.
5. Mantenha `GEMINI_MODEL = "gemini-3.5-flash-lite"`, salvo se decidir testar outro modelo disponível.
6. Nunca compartilhe `secrets.toml` nem o envie ao GitHub.

Use somente a chave publicável/anon. Não utilize `service_role` ou uma chave `sb_secret_` nesta aplicação.

## 4. Executar

No terminal do VS Code:

```powershell
streamlit run app.py
```

O navegador abrirá a tela de cadastro/login.

## 5. Criar o primeiro administrador

Após criar e confirmar sua própria conta, execute no SQL Editor do Supabase, substituindo o e-mail:

```sql
update public.profiles
set role = 'admin'
where id = (
    select id from auth.users where email = 'seu-email@exemplo.com'
);
```

O cadastro público sempre cria o papel `user`. O papel técnico `attendant` (Equipe de Suporte) e o papel `admin` são atribuídos administrativamente.

## 6. Testes locais

Execute:

```powershell
python -m unittest discover -s tests -v
```

Os testes automatizados verificam validações de entrada, solicitação de cadastro, verificação de `token_hash`, recuperação de senha e leitura do perfil. O cadastro, login, confirmação e recuperação reais exigem um projeto Supabase e SMTP configurados.

## 7. Avaliação da experiência

Após concluir uma resposta da IA, apresentar uma orientação de contingência ou encerrar um atendimento humano, o funcionário pode avaliar a experiência com uma nota de 1 a 5 estrelas. O comentário é opcional. Para habilitar a funcionalidade, execute `database/service_request_feedback_schema.sql` no SQL Editor do Supabase. Cada protocolo aceita uma única avaliação e as políticas RLS restringem a leitura ao próprio funcionário e à administração.

## 8. Segurança e limitações

- A chave publicável é usada em conjunto com políticas RLS.
- Senhas nunca são gravadas em tabelas próprias ou arquivos.
- Os links usam `token_hash` de uso único; os parâmetros são removidos da URL ao iniciar a validação.
- Tokens de sessão permanecem no cliente da sessão Streamlit atual.
- O fluxo real de e-mail deve ser testado no Supabase configurado.

## Estrutura principal

```text
ConectaDesk-IA/
├── app.py
├── services/
│   └── auth_service.py
├── repositories/
│   └── supabase_client.py
├── database/
│   └── schema.sql
├── data/
├── docs/
├── tests/
└── .streamlit/
```

## 8. Artigos e Orientações — integração com Supabase

O módulo `services/knowledge_service.py` realiza a recuperação TF-IDF em memória.
O módulo `repositories/knowledge_repository.py` consulta `public.knowledge_articles`
com o cliente Supabase da sessão autenticada. A consulta usa a chave publicável e
permanece sujeita às políticas RLS do usuário atual; não utiliza `service_role`.

Para executar os testes unitários locais:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Para validar consultas e permissões no Supabase real:

1. Confirme que `knowledge_schema.sql` foi executado e que existem os 12 artigos.
2. Mantenha sua conta com papel `admin`.
3. Crie e confirme uma segunda conta de teste e mantenha seu papel como `user`.
4. Na raiz do projeto, execute:

```powershell
.\.venv\Scripts\python.exe scripts/validate_knowledge_permissions.py
```

O script lê somente `SUPABASE_URL` e `SUPABASE_ANON_KEY` de `.streamlit/secrets.toml`.
Ele solicita as senhas pelo terminal usando entrada oculta e não as grava em disco.
Antes dos testes de escrita, pede autorização para criar dois artigos temporários.
Os artigos temporários são removidos ao final; caso a execução seja interrompida,
confira no Supabase os registros cujos IDs começam por `TSTACT`, `TSTINA` ou `TSTDEN`.

A validação verifica: leitura pelo administrador; leitura de artigos ativos pelo usuário;
ocultação de artigos inativos ao usuário; bloqueio de inserção, edição e exclusão pelo
usuário; edição e exclusão pelo administrador; e uma busca TF-IDF usando os artigos
consultados no banco real.


## 9. Chat — integração da Etapa 3.5

O chat autenticado segue este fluxo: valida a pergunta, consulta os artigos ativos no Supabase com a sessão atual, aplica a recuperação TF-IDF e, quando encontra um artigo com correspondência segura, envia a pergunta e o artigo ao Gemini. A resposta apresenta a referência do artigo usado.

A integração Gemini utiliza o SDK oficial `google-genai` e a Interactions API. O código padrão usa `gemini-3.5-flash-lite` com `thinking_level="minimal"`, configuração indicada para tarefas simples e sensíveis à latência. O tempo real de resposta ainda depende da rede, da disponibilidade e das cotas da API; portanto, a troca busca reduzir a demora, mas não garante um tempo fixo. O código não define um limite rígido de tokens para reduzir o risco de interrupção por corte de geração.

Se a recuperação não encontrar um artigo, o chat não solicita ao modelo que invente uma resposta. A aplicação informa que a dúvida precisa da Equipe de Suporte e registra a solicitação com Código do atendimento. Se a API Gemini falhar ou não estiver configurada, a aplicação exibe o texto original do artigo aprovado e identifica claramente esse modo de contingência.

Para configurar o Gemini, adicione `GEMINI_API_KEY` ao arquivo local `.streamlit/secrets.toml`. Não insira a chave em `app.py`, não a compartilhe no chat e não envie o arquivo real ao GitHub. O exemplo `secrets.toml.example` contém apenas um marcador fictício.

Os testes automatizados simulam a resposta do Gemini e não consomem a cota da API. A validação real depende de uma chave válida e deve ser realizada pelo chat após o login.


## 10. Códigos de atendimento e Histórico — Etapa 3.6

Cada pergunta enviada pelo chat é registrada em `public.service_requests`. O código do atendimento (campo técnico `protocolo`) é gerado pelo PostgreSQL no formato `CD-AAAAMMDD-NNNNNN`. O registro preserva usuário, pergunta, resposta, status, departamento, artigo de origem, fonte e data/hora.

Para habilitar essa etapa, execute uma única vez o script `database/service_requests_schema.sql` no SQL Editor do Supabase, depois de `database/schema.sql` e `database/knowledge_schema.sql`. O script cria a tabela, sequência, índices e políticas RLS. Ele não altera artigos, perfis nem usuários existentes.

As políticas permitem que cada funcionário insira e consulte somente os próprios registros. A Equipe de Suporte (papel técnico `attendant`) e os administradores podem consultar os registros para a Central de Suporte. Nesta etapa, não existem privilégios de edição ou exclusão diretas; isso preserva o histórico. As mudanças de situação são realizadas por operações específicas e autorizadas no banco.

A área autenticada do funcionário possui as opções `Chat` e `Histórico`. O Histórico apresenta até 50 solicitações recentes da conta autenticada. Se a tabela ainda não tiver sido criada, o Chat continuará mostrando a orientação, mas exibirá um aviso de que o Código do atendimento não pôde ser salvo.

### Validação após executar o SQL

1. Inicie a aplicação e entre com uma conta `user`.
2. Envie uma pergunta conhecida, por exemplo: `Como faço para solicitar minhas férias?`.
3. Confirme que a resposta apresenta um Código do atendimento no formato `CD-...`.
4. Abra `Histórico` e confira a pergunta, resposta, situação e orientação consultada.
5. Saia e entre novamente com a mesma conta; o atendimento deverá continuar no histórico.
6. No SQL Editor, confira os registros com:

```sql
select protocolo, user_id, pergunta, status, departamento, artigo_id, fonte, created_at
from public.service_requests
order by created_at desc
limit 20;
```

Para conferir a tabela e as políticas RLS:

```sql
select to_regclass('public.service_requests') as tabela_criada;

select policyname, cmd
from pg_policies
where schemaname = 'public'
  and tablename = 'service_requests'
order by policyname;

select
    has_table_privilege('authenticated', 'public.service_requests', 'SELECT') as pode_consultar,
    has_table_privilege('authenticated', 'public.service_requests', 'INSERT') as pode_inserir,
    has_table_privilege('authenticated', 'public.service_requests', 'UPDATE') as pode_atualizar,
    has_table_privilege('authenticated', 'public.service_requests', 'DELETE') as pode_excluir;
```

Resultado esperado dos privilégios: `pode_consultar = true`, `pode_inserir = true`, `pode_atualizar = false` e `pode_excluir = false`. As políticas RLS ainda limitam quais linhas cada perfil pode consultar ou inserir.

## Etapa 3.7 — Central de Suporte

Esta etapa acrescenta a Central de Suporte, com a área `Solicitações Recebidas` e uma conversa vinculada ao Código do atendimento:

- A Equipe de Suporte (papel técnico `attendant`) e os administradores visualizam as solicitações abertas.
- Uma pessoa da Equipe de Suporte atende uma solicitação; a operação é atômica para evitar duas atribuições simultâneas.
- Ao iniciar o atendimento, o ConectaDesk IA tenta gerar um resumo da conversa com Gemini, a partir da pergunta original e das mensagens já registradas.
- O funcionário pode adicionar informações em `Histórico` sem abrir outra solicitação.
- A Equipe de Suporte responde dentro da mesma solicitação; a conversa fica disponível para o funcionário.
- A pessoa responsável da Equipe de Suporte ou um administrador pode concluir a solicitação.
- As mensagens e alterações de status usam funções PostgreSQL autorizadas; a aplicação não recebe permissão de atualização direta na tabela.

### Atualização do Supabase para a Etapa 3.7

1. Confirme que `database/service_requests_schema.sql` já foi executado (Etapa 3.6).
2. No SQL Editor do Supabase, execute todo o conteúdo de `database/human_support_schema.sql`.
3. Confira se a tabela `service_request_messages`, as novas colunas de atribuição e as funções `claim_service_request`, `post_service_request_message`, `save_service_request_summary` e `close_service_request` foram criadas.
4. Para testar a Central de Suporte, use uma segunda conta já confirmada e atribua a ela o papel técnico `attendant` pelo SQL Editor. Substitua o e-mail pelo da conta de teste:

```sql
update public.profiles
set role = 'attendant'
where id = (
    select id from auth.users where email = 'email-da-conta-de-atendente@exemplo.com'
);
```

O cadastro público continua criando somente usuários com papel `user`. Não inclua senha, token ou chave em scripts, evidências ou no GitHub.

### Teste funcional da Central de Suporte

1. Entre como `user` (Funcionário) e envie uma pergunta que não exista nos artigos ativos. Anote o Código do atendimento criado.
2. Entre como `attendant` (Equipe de Suporte) e abra `Central de Suporte` → `Solicitações Recebidas`.
3. Selecione `Atender solicitação` e confira o resumo da conversa preparado com IA.
4. Envie uma mensagem ao funcionário e conclua a solicitação.
5. Entre novamente como o funcionário e confira a resposta e o histórico de mensagens em `Histórico`.

Se `GEMINI_API_KEY` não estiver configurada ou o modelo não concluir o resumo, o protocolo permanece funcional; a pergunta original e as mensagens ficam disponíveis para leitura manual.

### Situações internas e textos apresentados

- `encaminhar`: exibido como **Aguardando a Equipe de Suporte**.
- `em_atendimento`: exibido como **Em atendimento pela Equipe de Suporte**.
- `aguardando_usuario`: exibido como **Aguardando sua resposta**.
- `encerrado`: exibido como **Concluído**.

As solicitações são atualizadas quando a tela é carregada ou quando a Equipe de Suporte usa o botão **Atualizar solicitações**. Notificações externas e atribuição administrativa a uma pessoa específica ficam fora desta etapa.


## 11. Nomenclatura da interface

Os nomes abaixo são usados na interface para facilitar a compreensão por funcionários e pela Equipe de Suporte. Os identificadores técnicos permanecem iguais no banco e no código.

| Nome apresentado na aplicação | Identificador ou significado técnico |
|---|---|
| Chat | Interface de perguntas e respostas com o assistente |
| Histórico | Consulta às solicitações anteriores do funcionário |
| Equipe de Suporte | Papel técnico `attendant` |
| Central de Suporte | Área da aplicação destinada aos perfis `attendant` e `admin` |
| Solicitações Recebidas | Lista de solicitações que aguardam acompanhamento |
| Código do atendimento | Campo técnico `protocolo` |
| Atender solicitação | Atribuir a solicitação à pessoa da Equipe de Suporte autenticada |
| Resumo da conversa | Resumo interno produzido com apoio do Gemini |
| Concluir solicitação | Encerrar o atendimento, preservando o histórico |

Os valores internos de `role` (`user`, `attendant`, `admin`) e `status` (por exemplo, `encaminhar`, `em_atendimento`, `aguardando_usuario` e `encerrado`) não foram renomeados. Somente os textos apresentados na interface foram ajustados.


## Etapa 3.8 — Escolha antes do encaminhamento

Quando a IA não encontra orientação suficiente ou não consegue concluir uma resposta, o funcionário agora decide se deseja enviar a solicitação à Equipe de Suporte. As decisões ficam no Histórico. Antes de testar, execute `database/support_choice_migration.sql` no Supabase. Consulte `docs/ETAPA_3_8_ESCOLHA_ENCAMINHAMENTO.md`.

## Etapa 3.10 — Painel administrativo

O perfil `admin` possui a seção **Visão Geral**, com indicadores reais de solicitações, respostas concluídas pela IA, orientações apresentadas diretamente dos artigos, encaminhamentos à Equipe de Suporte, avaliações, distribuição por departamento e evolução no tempo. O painel oferece filtros de 7, 30 e 90 dias ou todo o período.

Antes de usar a nova seção, execute `database/admin_dashboard_read_policy.sql` no SQL Editor do Supabase. Essa migração permite que administradores consultem todos os registros de solicitações para calcular os indicadores, mantendo funcionários limitados aos próprios registros e a Equipe de Suporte limitada às solicitações encaminhadas. A tabela de avaliações já possui política de leitura para administradores.

Consulte `docs/ETAPA_3_10_PAINEL_ADMINISTRATIVO.md` para as definições de cada indicador, regras de acesso e limitações.

## 11. Lacunas de conhecimento — Etapa 3.11

A Visão Geral administrativa possui a seção **Lacunas de conhecimento**. Ela analisa solicitações cujo `processing_status` original é `encaminhar`, agrupa perguntas por semelhança textual e apresenta frequência, exemplos e primeira/última ocorrência. O resultado é uma sugestão de revisão, não uma conclusão automática de que duas perguntas têm o mesmo significado.

A análise exclui erros de consulta à base, falhas do Gemini, respostas incompletas, perguntas inválidas e pedidos de esclarecimento. A escolha posterior do funcionário (enviar ou não ao suporte) não altera o resultado original da recuperação. Antes de apresentar cada grupo, o sistema testa novamente as perguntas contra os artigos ativos; quando um artigo passa a responder à pergunta, a lacuna deixa de aparecer como aberta.

Somente o perfil `admin` pode consultar e revisar as sugestões. A análise não carrega nome ou e-mail do funcionário para a tela e mascara e-mails e sequências numéricas longas nos exemplos. Os status de revisão são `pendente`, `em_analise`, `artigo_cadastrado` e `descartada`. Nenhum artigo é criado ou publicado automaticamente.

Para habilitar a funcionalidade, execute uma única vez `database/knowledge_gaps_migration.sql` no SQL Editor do Supabase após as etapas 3.6 a 3.10. A migração adiciona `processing_status` a `service_requests` e cria `knowledge_gap_reviews`, com RLS exclusiva para administradores. Para registros antigos, somente os que já possuíam `status = 'encaminhar'` recebem preenchimento retroativo; outros estados antigos não são inferidos, pois poderiam representar falhas ou contingências.

A análise percorre até 20.000 solicitações, com paginação. O agrupamento é lexical (Jaccard e equivalências simples), não semântico; por isso, o administrador deve conferir as perguntas antes de decidir se um novo artigo é necessário.

## 9. Gestão de Artigos e Orientações — Etapa 3.12

O perfil `admin` possui a seção **Artigos e Orientações**, com cadastro, pesquisa, edição, ativação e desativação de procedimentos. Os identificadores são gerados automaticamente por departamento (por exemplo, `RH004`, `TI004`, `FIN004` e `ADM004`). O ID não pode ser alterado após o cadastro.

A aplicação não exclui artigos: a desativação preserva o registro e as referências de atendimentos anteriores. O Chat consulta somente artigos ativos. Uma sugestão de Lacunas de conhecimento pode preencher a pergunta de exemplo no formulário de novo artigo; depois do cadastro, a revisão relacionada é marcada como `artigo_cadastrado`.

Execute uma única vez `database/knowledge_admin_migration.sql` no SQL Editor do Supabase. A migração cria a função de cadastro transacional, remove a política de exclusão e revoga o privilégio `DELETE` dos usuários autenticados. A área administrativa e as operações também são protegidas por verificações de perfil e RLS.

Consulte `docs/ETAPA_3_12_GESTAO_ARTIGOS.md` para os detalhes e as verificações SQL.


## Etapa 3.13 — Publicação no Streamlit Community Cloud

A aplicação está preparada para publicação pelo Streamlit Community Cloud, que conecta a hospedagem ao repositório GitHub. A estrutura do repositório deve manter `app.py`, `requirements.txt` e `.streamlit/config.toml` na raiz.

### Antes de publicar

1. Execute a suíte de testes localmente.
2. Confira `git status` e confirme que `.streamlit/secrets.toml`, `.env`, `.venv`, logs e credenciais não serão enviados.
3. Mantenha `.streamlit/secrets.toml.example` como modelo sem credenciais reais.
4. Use Python 3.12 na configuração de publicação, igual ao ambiente local do projeto.
5. Antes do primeiro push público, confira e registre as versões locais das dependências principais (`streamlit`, `supabase` e `google-genai`) e fixe essas versões em `requirements.txt` para tornar o deploy reproduzível.

### Publicar no GitHub

Crie um repositório vazio no GitHub e, na raiz desta pasta, execute os comandos abaixo, substituindo a URL do repositório. Não execute `git add` antes de conferir o `.gitignore` e a lista de arquivos.

```powershell
git init
git status --short
git add .
git status --short
git commit -m "feat: prepara publicacao do ConectaDesk IA"
git branch -M main
git remote add origin https://github.com/SEU-USUARIO/ConectaDesk-IA.git
git push -u origin main
```

### Publicar no Streamlit Community Cloud

1. Acesse `https://share.streamlit.io/` e entre com GitHub.
2. Autorize o acesso ao repositório que contém o ConectaDesk IA.
3. Selecione **Create app**, escolha o repositório, a branch `main` e o arquivo principal `app.py`.
4. Em **Advanced settings**, selecione Python 3.12.
5. Defina um subdomínio disponível, por exemplo `conectadesk-ia`.
6. Na área **Secrets**, cole as configurações necessárias (não as coloque no GitHub):

```toml
SUPABASE_URL = "https://SEU-PROJETO.supabase.co"
SUPABASE_ANON_KEY = "SUA_CHAVE_PUBLICAVEL"
APP_BASE_URL = "https://SEU-SUBDOMINIO.streamlit.app"
GEMINI_API_KEY = "SUA_CHAVE_GEMINI"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

Substitua todos os valores de exemplo pelos valores reais. Use somente a chave publicável do Supabase, nunca `service_role` ou `sb_secret_`. A hospedagem recebe as credenciais pelo gerenciador de Secrets do Streamlit, não por arquivos versionados.

### Atualizar os retornos de autenticação no Supabase

Depois de escolher o subdomínio definitivo, abra **Authentication > URL Configuration** no Supabase:

- Defina `Site URL` como `https://SEU-SUBDOMINIO.streamlit.app`.
- Em `Redirect URLs`, adicione `https://SEU-SUBDOMINIO.streamlit.app/**`.
- No campo `APP_BASE_URL` dos Secrets do Streamlit, use exatamente `https://SEU-SUBDOMINIO.streamlit.app` (sem barra final).

Mantenha os endereços locais já cadastrados se ainda utiliza o ambiente local. Teste cadastro, confirmação de e-mail e recuperação de senha no endereço publicado; os links dependem dessas URLs.

### Validação após a publicação

- Abrir o link público em janela anônima e confirmar que o visitante não acessa dados internos sem login.
- Testar login dos três perfis (`user`, `attendant` e `admin`).
- Testar Chat, Histórico, escolha de encaminhamento, Central de Suporte, avaliação, Visão Geral, Lacunas de conhecimento e Artigos e Orientações.
- Confirmar que um artigo ativo é recuperado e que um artigo inativo não é usado pelo Chat.
- Testar confirmação de cadastro e recuperação de senha por e-mail no domínio publicado.
- Verificar os logs do Streamlit em caso de falha, sem copiar tokens ou segredos para evidências.

A aplicação utiliza o Supabase para persistência; não grave dados permanentes no sistema de arquivos efêmero da hospedagem. A sessão de autenticação atual usa `st.session_state`; atualizar completamente a página pode exigir novo login, limitação já conhecida e aceita nesta versão.
