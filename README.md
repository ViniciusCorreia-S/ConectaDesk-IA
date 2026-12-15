# ConectaDesk IA

Aplicação web de atendimento inteligente da ConectaTech (organização fictícia).

## Etapa atual

Esta versão inicial prepara a autenticação de usuários com Supabase Auth:

- Cadastro com nome, e-mail e senha.
- Confirmação do cadastro por código de e-mail.
- Login com e-mail e senha.
- Solicitação de recuperação de senha por e-mail.
- Redefinição de senha utilizando código de recuperação.
- Perfil de acesso (`user`, `attendant` ou `admin`).
- Proteção inicial do painel após o login.

As áreas de atendimento, protocolos, fila de atendentes, administração e integração Gemini ainda serão implementadas nas próximas etapas.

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
2. No painel do projeto, copie a URL e a chave publicável (anon/public key).
3. Abra `Project Settings > API Keys` (a nomenclatura pode variar conforme a versão do painel).
4. No SQL Editor, execute todo o conteúdo de `database/schema.sql`.
5. Em `Authentication > Providers > Email`, mantenha a confirmação de e-mail habilitada.
6. Em `Authentication > Email Templates`, ajuste os modelos de confirmação e recuperação para exibir o token numérico usando `{{ .Token }}`. O modelo de confirmação deve permitir que o usuário copie o código; o modelo de recuperação também deve exibir o código.
7. Configure o limite de validade e os limites de envio conforme as opções do projeto.

Exemplo de conteúdo para o modelo **Confirm signup**:

```html
<h2>Confirme seu cadastro no ConectaDesk IA</h2>
<p>Use este código para confirmar seu endereço de e-mail:</p>
<p><strong>{{ .Token }}</strong></p>
```

Exemplo de conteúdo para o modelo **Reset password**:

```html
<h2>Redefinição de senha</h2>
<p>Use este código para redefinir sua senha:</p>
<p><strong>{{ .Token }}</strong></p>
```

O fluxo de recuperação por código depende desses modelos. O envio de e-mails em uso real poderá exigir SMTP próprio, pois o serviço de e-mail padrão do Supabase possui limites reduzidos para testes.

## 3. Configurar as credenciais localmente

1. Dentro de `.streamlit`, copie `secrets.toml.example` para `secrets.toml`.
2. Preencha `SUPABASE_URL` e `SUPABASE_ANON_KEY` com os valores do seu projeto.
3. Nunca compartilhe esse arquivo nem o envie ao GitHub.

A chave publicável/anon é destinada ao uso do cliente e deve ser combinada com as políticas RLS. Não utilize `service_role` ou uma chave `sb_secret_` nesta aplicação.

## 4. Executar

No terminal do VS Code:

```powershell
streamlit run app.py
```

O navegador abrirá a tela de cadastro/login.

## 5. Criar o primeiro administrador

Por segurança, qualquer pessoa que se cadastrar recebe apenas o papel `user`. O formulário público não permite selecionar `attendant` ou `admin`.

Depois de criar e confirmar sua própria conta, execute no SQL Editor do Supabase, substituindo o e-mail:

```sql
update public.profiles
set role = 'admin'
where id = (
    select id from auth.users where email = 'seu-email@exemplo.com'
);
```

Os perfis de atendente também devem ser atribuídos por um administrador autorizado no banco, até que a tela de gestão de usuários seja implementada.

## 6. Testes locais

Execute:

```powershell
python -m unittest discover -s tests -v
```

Os testes desta etapa verificam as validações locais. O cadastro, login, confirmação e recuperação reais exigem um projeto Supabase configurado.

## Estrutura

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
│   ├── seed/
│   └── imports/
├── docs/
├── tests/
├── .streamlit/
├── requirements.txt
└── README.md
```

## Segurança e limitações desta etapa

- A sessão do cliente Supabase permanece na sessão ativa do Streamlit. Nesta versão inicial, um recarregamento completo do navegador pode exigir novo login.
- A tabela `profiles` permite que cada usuário autenticado leia somente o próprio perfil.
- Usuários não podem inserir ou alterar seu papel pela interface pública.
- Nunca armazene senhas ou tokens em CSV, logs ou código-fonte.
- As funções de atendimento e os dados privados serão protegidos com políticas RLS próprias quando forem desenvolvidos.
