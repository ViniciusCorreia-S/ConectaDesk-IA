# Publicação do ConectaDesk IA

## Estrutura esperada no GitHub

A raiz do repositório precisa conter:

```text
ConectaDesk-IA/
├── app.py
├── requirements.txt
├── .gitignore
├── .streamlit/
│   ├── config.toml
│   └── secrets.toml.example
├── database/
├── docs/
├── repositories/
├── services/
└── tests/
```

O arquivo real `.streamlit/secrets.toml` não pode ser versionado. O `.gitignore` do projeto já o exclui.

## 1. Auditoria antes do Git

Na raiz do projeto, execute:

```powershell
git status --short
git check-ignore -v .streamlit/secrets.toml .env .venv
```

Confirme que `.streamlit/secrets.toml`, `.env` e `.venv` não aparecem como arquivos a adicionar. Não inclua chaves, senhas, tokens, logs, capturas com dados pessoais ou backups do banco.

Rode os testes:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

As versões abaixo foram fixadas com base no ambiente local validado:

```text
streamlit==1.68.0
supabase==2.34.3
google-genai==3.11.1
```

Não altere essas versões antes da publicação sem executar novamente a suíte de testes. O objetivo é manter o ambiente da hospedagem o mais próximo possível do ambiente validado localmente.

## 2. GitHub

1. Crie um repositório vazio (sem README, licença ou `.gitignore` inicial).
2. Na pasta do projeto, execute:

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

3. Revise o conteúdo do repositório no GitHub. Se encontrar segredo enviado por engano, remova-o e faça a rotação/revogação da credencial; apagar o arquivo em um commit posterior não desfaz sua exposição no histórico.

## 3. Streamlit Community Cloud

1. Acesse https://share.streamlit.io/ e entre com GitHub.
2. Autorize o acesso ao repositório.
3. Crie um app selecionando repositório, branch `main` e caminho `app.py`.
4. Em Advanced settings, selecione Python 3.12 (o mesmo ambiente usado localmente).
5. Escolha o subdomínio do aplicativo.
6. Cole os Secrets abaixo, preenchidos com valores reais, na área **Secrets** da configuração do app:

```toml
SUPABASE_URL = "https://SEU-PROJETO.supabase.co"
SUPABASE_ANON_KEY = "SUA_CHAVE_PUBLICAVEL"
APP_BASE_URL = "https://SEU-SUBDOMINIO.streamlit.app"
GEMINI_API_KEY = "SUA_CHAVE_GEMINI"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

Não cole esses valores no chat ou no GitHub. Não use chave `service_role` ou `sb_secret_`.

## 4. Supabase — URLs de autenticação

Depois de definir o endereço público, abra Authentication > URL Configuration:

- `Site URL`: `https://SEU-SUBDOMINIO.streamlit.app`.
- `Redirect URLs`: adicione `https://SEU-SUBDOMINIO.streamlit.app/**`.
- `APP_BASE_URL` no Streamlit Secrets: exatamente `https://SEU-SUBDOMINIO.streamlit.app`, sem barra final.

Mantenha os URLs locais existentes caso ainda use o ambiente local.

## 5. Testes após deploy

- Abertura pública sem login não revela dados internos.
- Login e permissões dos perfis `user`, `attendant` e `admin`.
- Cadastro, confirmação e recuperação de senha por e-mail no domínio público.
- Chat com artigo ativo; artigo inativo não aparece no Chat.
- Histórico e escolha de encaminhamento.
- Central de Suporte, mensagens e conclusão.
- Avaliação de atendimento.
- Visão Geral e filtros administrativos.
- Lacunas de conhecimento e persistência de revisões.
- Cadastro, edição e desativação de artigos.

A persistência de dados é realizada pelo Supabase. O sistema de arquivos da hospedagem não deve ser usado para armazenar dados permanentes. A sessão atual usa `st.session_state`, portanto uma atualização completa da página pode exigir novo login; essa limitação é conhecida nesta versão.
