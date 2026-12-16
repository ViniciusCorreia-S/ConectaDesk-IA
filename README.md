# ConectaDesk IA

Aplicação web de atendimento inteligente da ConectaTech (organização fictícia).

## Etapa atual

Esta versão prepara a autenticação com Supabase Auth:

- Cadastro com nome, e-mail e senha.
- Confirmação de cadastro por link usando `token_hash`.
- Login com e-mail e senha.
- Solicitação de recuperação de senha por link.
- Redefinição da senha após validação do link.
- Perfil de acesso (`user`, `attendant` ou `admin`).
- Proteção inicial da área autenticada.

As áreas de atendimento, protocolos, fila de atendentes, administração e integração Gemini serão implementadas nas próximas etapas.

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
4. Nunca compartilhe `secrets.toml` nem o envie ao GitHub.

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

O cadastro público sempre cria o papel `user`. Os papéis de atendente e administrador são atribuídos administrativamente.

## 6. Testes locais

Execute:

```powershell
python -m unittest discover -s tests -v
```

Os testes automatizados verificam validações de entrada, solicitação de cadastro, verificação de `token_hash`, recuperação de senha e leitura do perfil. O cadastro, login, confirmação e recuperação reais exigem um projeto Supabase e SMTP configurados.

## 7. Segurança e limitações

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
