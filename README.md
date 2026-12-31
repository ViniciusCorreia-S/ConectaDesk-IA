# ConectaDesk IA

**Assistente inteligente para suporte interno, com recuperação de procedimentos aprovados, respostas apoiadas por IA e acompanhamento de solicitações.**

<p align="left">
  <a href="https://conectadesk-ia-bhxu8aj3caakwrnk6qjzgi.streamlit.app/">Acessar aplicação</a>
</p>

O **ConectaDesk IA** é uma aplicação web desenvolvida como projeto acadêmico para a empresa fictícia ConectaTech. A solução ajuda funcionários a localizar procedimentos internos, consultar respostas fundamentadas em uma base de conhecimento e acompanhar solicitações que precisam de atendimento humano.

> **Contexto do projeto:** a ConectaTech e seus procedimentos são fictícios. A aplicação é uma demonstração acadêmica e não deve ser utilizada para tratar informações corporativas reais ou dados pessoais sensíveis.

---

## 1. Problema e objetivo

Dúvidas recorrentes sobre férias, benefícios, acesso a sistemas, reembolsos e outros procedimentos podem sobrecarregar equipes de suporte e dificultar a padronização das orientações.

O ConectaDesk IA centraliza esse fluxo. Quando encontra um artigo adequado, utiliza o conteúdo aprovado como referência para elaborar uma resposta. Quando não encontra orientação suficiente, evita inventar um procedimento e permite que o funcionário encaminhe a solicitação à Equipe de Suporte.

## 2. Funcionalidades

### Funcionário (`user`)

- Cadastro, confirmação de e-mail, login e recuperação de senha.
- Chat para consultar procedimentos internos.
- Respostas com indicação do artigo utilizado como fonte.
- Aviso quando a base não contém informação suficiente, com opção de encaminhar a dúvida à Equipe de Suporte.
- Histórico de solicitações com código de atendimento persistente.
- Complementação de informações em solicitações em andamento.
- Avaliação de atendimentos elegíveis com nota de 1 a 5 e comentário opcional.
- Aviso de Privacidade apresentado durante o cadastro.

### Equipe de Suporte (`attendant`)

- Central de Suporte com lista de solicitações encaminhadas.
- Atribuição de solicitações à pessoa atendente.
- Consulta ao contexto e às mensagens do atendimento.
- Resumo de conversa gerado com apoio do Gemini, quando disponível.
- Troca de mensagens com o funcionário e conclusão da solicitação.

### Administração (`admin`)

- Dashboard com indicadores de solicitações, respostas, encaminhamentos, departamentos e avaliações.
- Filtros por período e visualização da evolução dos atendimentos.
- Área **Dúvidas sem resposta** para identificar perguntas que podem indicar lacunas na base.
- Revisão administrativa das sugestões de conteúdo, sem publicação automática.
- Gestão da Base de Conhecimento: cadastro, pesquisa, edição, ativação e desativação de artigos.

## 3. Como a IA funciona

O fluxo de atendimento é dividido em duas etapas principais: recuperação de informação e geração de resposta.

1. O funcionário envia uma pergunta pelo Chat.
2. A aplicação consulta os artigos ativos no Supabase, respeitando as permissões do usuário.
3. O serviço de recuperação utiliza **TF-IDF e similaridade de cosseno** para ordenar os artigos. Também aplica normalização textual e equivalências lexicais explícitas para algumas variações de palavras.
4. Quando existe uma correspondência considerada segura, a pergunta e o conteúdo do artigo são enviados ao **Google Gemini**.
5. O Gemini elabora uma resposta em português, limitada ao conteúdo do artigo aprovado. A resposta apresenta a referência utilizada.
6. Se não houver artigo suficientemente relacionado, a aplicação não solicita ao modelo que invente uma orientação e oferece a opção de atendimento humano.
7. Se a geração com Gemini falhar, a aplicação pode apresentar o texto original do artigo como contingência, identificando esse modo de resposta.

### Controles da geração

As instruções enviadas ao modelo determinam que ele:

- utilize exclusivamente o conteúdo do artigo fornecido;
- não invente regras, prazos, documentos, links, contatos ou etapas;
- informe quando um detalhe não estiver especificado;
- recomende a Equipe de Suporte quando a documentação não for suficiente.

A integração utiliza o SDK `google-genai` e a Interactions API. O código atual define `gemini-3.5-flash-lite` como modelo padrão e utiliza `store=False` nas interações.

**Limitação importante:** TF-IDF é uma técnica de recuperação textual/lexical, não uma busca semântica baseada em embeddings. Sua pontuação de similaridade não representa a probabilidade de uma resposta estar correta.

## 4. Avaliação com o histórico do Supabase

Foi realizada uma análise retrospectiva da exportação da tabela de solicitações e da base de conhecimento inicial. O histórico continha **47 registros**, correspondentes a **31 perguntas distintas após normalização textual**. Dois registros de teste associados a um artigo temporário (`ADM004`) foram excluídos. A avaliação principal considerou, portanto, **29 perguntas distintas**.

A classificação foi feita comparando a pergunta, o artigo registrado e os 12 artigos da base inicial. Os resultados da recuperação foram:

| Indicador da recuperação | Resultado | Interpretação |
|---|---:|---|
| Acurácia da busca | **89,7%** | 26 decisões corretas em 29 perguntas. |
| Precisão (Precision) | **100%** | 17 artigos selecionados eram relevantes nos casos classificados como correspondência. |
| Recall | **85,0%** | 17 dos 20 casos que deveriam encontrar um artigo foram recuperados. |
| F1-Score | **91,9%** | Equilíbrio entre precisão e recall. |

### Matriz de classificação da recuperação

| Resultado | Quantidade |
|---|---:|
| Verdadeiros positivos (artigo relevante encontrado) | 17 |
| Verdadeiros negativos (ausência de artigo corretamente identificada) | 9 |
| Falsos negativos (artigo esperado não recuperado) | 3 |
| Falsos positivos (artigo irrelevante selecionado) | 0 |
| **Total** | **29** |

Também foi feita uma revisão manual de **26 registros** associados aos artigos oficiais da base inicial. Nessa revisão, as respostas registradas foram consideradas coerentes com o conteúdo de suas fontes. Esse resultado é uma verificação manual de aderência à documentação, não uma medição estatística independente da acurácia do Gemini.

### Como interpretar os números

- Os percentuais de acurácia, precisão, recall e F1-Score avaliam a **etapa de recuperação dos artigos**, não a qualidade geral do modelo Gemini.
- A revisão das 26 respostas é limitada ao histórico disponível e não permite afirmar que o Gemini acerta 100% das perguntas.
- A avaliação é exploratória: utiliza um conjunto pequeno de perguntas reais, com repetições no histórico, e classificação manual dos resultados esperados.
- O arquivo exportado registra o artigo selecionado, mas não preserva o ranking completo dos resultados; por isso, não foi possível calcular Recall@3.
- Os dados analisados não permitem medir, isoladamente, a qualidade de todas as respostas futuras, latência média, custo por pergunta ou satisfação geral dos usuários.

A análise identificou três perguntas para as quais havia artigo relacionado, mas a recuperação não o selecionou. Esses casos indicam oportunidades para ampliar sinônimos, exemplos e palavras-chave da base, além de revisar os limiares de correspondência e ambiguidade.

## 5. Testes

A aplicação possui testes automatizados em Python para validar regras e serviços sem depender de chamadas reais ao Gemini. Os testes cobrem, entre outros pontos:

- validação de entradas e fluxos de autenticação;
- recuperação de artigos e regras de correspondência;
- geração de respostas e tratamento de falhas do Gemini;
- permissões e operações dos repositórios;
- histórico, encaminhamento e atendimento humano;
- avaliações, Dashboard e identificação de dúvidas sem resposta;
- aviso de privacidade e verificações básicas de interface.

Na execução de validação registrada durante o desenvolvimento, **164 testes automatizados foram aprovados**. Essa execução antecedeu os últimos ajustes visuais da interface; recomenda-se executar novamente a suíte no código atual antes de utilizar o número como evidência de uma nova validação.

Para executar os testes localmente:

```powershell
python -m unittest discover -s tests -v
```

Os testes automatizados utilizam dependências simuladas para não consumir a cota da API Gemini. Cadastro, autenticação, e-mail, políticas RLS e operações reais do Supabase também precisam de validação funcional no ambiente configurado.

## 6. Tecnologias utilizadas

| Tecnologia | Aplicação no projeto |
|---|---|
| Python 3.12+ | Linguagem principal. |
| Streamlit 1.68.0 | Interface web. |
| Supabase Auth | Cadastro, login e autenticação. |
| Supabase / PostgreSQL | Persistência de artigos, perfis, atendimentos, mensagens e avaliações. |
| Row Level Security (RLS) | Restrições de leitura e escrita conforme usuário e perfil. |
| TF-IDF e similaridade de cosseno | Recuperação textual de artigos. |
| Google Gemini (`gemini-3.5-flash-lite`) | Geração de respostas e resumos de apoio à Equipe de Suporte. |
| `google-genai` 3.11.1 | Integração Python com a API Gemini. |
| `supabase` 2.34.3 | Integração Python com o Supabase. |

As dependências principais estão fixadas em `requirements.txt`.

## 7. Estrutura do repositório

```text
ConectaDesk-IA/
├── .streamlit/
│   └── config.toml
├── assets/
│   ├── icon.png
│   └── icon.svg
├── data/
│   ├── imports/
│   └── seed/
├── database/          # esquema inicial e migrações SQL
├── docs/              # documentação técnica e funcional
├── repositories/      # acesso ao Supabase
├── scripts/           # scripts auxiliares e validações
├── services/          # autenticação, chat, IA e regras de negócio
├── tests/             # testes automatizados
├── ui/                # componentes e estilos da interface
├── app.py             # ponto de entrada Streamlit
├── requirements.txt
└── README.md
```

## 8. Executar localmente

### Pré-requisitos

- Python 3.12 ou superior.
- Git.
- Projeto Supabase configurado.
- Chave de API do Google AI Studio para habilitar a geração com Gemini.

### 8.1 Clonar o repositório e instalar dependências

```powershell
git clone https://github.com/ViniciusCorreia-S/ConectaDesk-IA.git
cd ConectaDesk-IA
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Se a ativação pelo PowerShell estiver bloqueada, utilize o CMD:

```cmd
.venv\Scripts\activate.bat
```

### 8.2 Configurar o Supabase

Crie um projeto no Supabase. No **SQL Editor**, aplique os scripts da pasta `database/` na ordem abaixo, respeitando as dependências e sem reaplicar migrações já executadas no projeto:

1. `schema.sql` — perfis e criação automática do perfil do usuário.
2. `knowledge_schema.sql` — tabela e políticas da Base de Conhecimento.
3. `import_knowledge_articles.sql` — carga dos artigos iniciais.
4. `service_requests_schema.sql` — solicitações e códigos de atendimento.
5. `human_support_schema.sql` — mensagens, atribuição e conclusão do atendimento humano.
6. `support_choice_migration.sql` — escolha do funcionário antes do encaminhamento.
7. `service_request_feedback_schema.sql` — avaliações dos atendimentos.
8. `admin_dashboard_read_policy.sql` — leitura administrativa para indicadores.
9. `knowledge_gaps_migration.sql` — revisão de dúvidas sem resposta.
10. `knowledge_admin_migration.sql` — cadastro administrativo de artigos e bloqueio de exclusão.
11. `privacy_notice_migration.sql` — registro da ciência do Aviso de Privacidade.

Consulte também [`docs/CONFIGURACAO_SUPABASE.md`](docs/CONFIGURACAO_SUPABASE.md) e os arquivos individuais de documentação antes de configurar um banco existente.

Após criar e confirmar a conta que será administradora, atribua o papel `admin` pelo SQL Editor, substituindo o e-mail:

```sql
update public.profiles
set role = 'admin'
where id = (
    select id
    from auth.users
    where email = 'seu-email@exemplo.com'
);
```

O cadastro público cria usuários com o papel `user`. Os papéis `attendant` e `admin` devem ser atribuídos administrativamente.

### 8.3 Configurar credenciais

Crie manualmente o arquivo `.streamlit/secrets.toml` na máquina local, com os dados do seu ambiente:

```toml
SUPABASE_URL = "https://SEU-PROJETO.supabase.co"
SUPABASE_ANON_KEY = "SUA_CHAVE_PUBLICAVEL"
APP_BASE_URL = "http://localhost:8501"
GEMINI_API_KEY = "SUA_CHAVE_GEMINI"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

- Use somente a chave publicável/anon do Supabase no cliente da aplicação. **Não utilize `service_role` ou `sb_secret_`.**
- Obtenha `GEMINI_API_KEY` no Google AI Studio.
- Não coloque credenciais em `app.py`, commits, capturas de tela ou mensagens.
- O `.gitignore` já exclui `.streamlit/secrets.toml`; mantenha esse arquivo fora do GitHub.
- Configure no Supabase os endereços de retorno de autenticação correspondentes ao ambiente local (`http://localhost:8501`) e ao endereço publicado. Consulte `docs/CONFIGURACAO_SUPABASE.md`.

### 8.4 Iniciar a aplicação

```powershell
streamlit run app.py
```

A aplicação ficará disponível, por padrão, em `http://localhost:8501`.

## 9. Publicação

A versão demonstrativa está publicada no Streamlit Community Cloud:

**[Abrir ConectaDesk IA](https://conectadesk-ia-bhxu8aj3caakwrnk6qjzgi.streamlit.app/)**

A publicação utiliza o repositório GitHub, `requirements.txt` e as credenciais cadastradas na área **Secrets** do Streamlit Community Cloud. O `APP_BASE_URL` e os endereços de retorno do Supabase devem corresponder ao domínio público configurado.

Instruções complementares: [`docs/PUBLICACAO.md`](docs/PUBLICACAO.md).

## 10. Segurança, privacidade e limitações

- A aplicação utiliza autenticação, perfis (`user`, `attendant` e `admin`) e políticas RLS no Supabase.
- Senhas não são armazenadas em tabelas próprias da aplicação.
- As chaves de integração ficam fora do repositório.
- A aplicação informa como os dados são tratados no Aviso de Privacidade e registra a versão apresentada no cadastro.
- O uso de `store=False` na chamada ao Gemini não substitui a análise dos termos do provedor, a minimização de dados ou os controles necessários em uma implantação real.
- A ConectaTech é fictícia e os artigos da base são demonstrativos.
- O protótipo não possui política automática de retenção e descarte de dados, nem canal institucional real para solicitações de privacidade.
- Não foi realizada auditoria independente de segurança nem certificação formal de acessibilidade.
- A busca TF-IDF pode não reconhecer perguntas com vocabulário muito diferente dos artigos cadastrados.
- A aplicação depende da disponibilidade e das cotas dos serviços externos Supabase, Streamlit e Google Gemini.

**O projeto não declara conformidade integral com a LGPD nem prontidão para produção empresarial.** Uma implantação real exigiria avaliação jurídica e de privacidade, definição de bases legais e prazos de retenção, revisão de contratos com fornecedores, testes de segurança, monitoramento e operação.

## 11. Documentação complementar

- [Chat e recuperação da Base de Conhecimento](docs/CHAT.md)
- [Protocolos e histórico de atendimentos](docs/ATENDIMENTOS.md)
- [Central de Suporte](docs/ATENDIMENTO_HUMANO.md)
- [Dashboard e métricas administrativas](docs/PAINEL_ADMINISTRATIVO.md)
- [Dúvidas sem resposta](docs/LACUNAS_CONHECIMENTO.md)
- [Gestão da Base de Conhecimento](docs/GESTAO_ARTIGOS.md)
- [Avaliação da experiência de atendimento](docs/AVALIACAO_ATENDIMENTO.md)
- [Aviso de Privacidade](docs/AVISO_DE_PRIVACIDADE.md)
- [Configuração do Supabase](docs/CONFIGURACAO_SUPABASE.md)
- [Publicação](docs/PUBLICACAO.md)

---

## Sobre o projeto

O ConectaDesk IA foi desenvolvido como projeto integrador acadêmico, com foco na aplicação prática de Python, desenvolvimento web, integração com IA generativa, banco de dados, autenticação, controle de acesso, testes e documentação.
