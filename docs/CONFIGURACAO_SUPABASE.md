# Configuração do Supabase — ConectaDesk IA

## 1. Credenciais necessárias

- `SUPABASE_URL`: URL HTTPS do projeto.
- `SUPABASE_ANON_KEY`: chave publicável (`sb_publishable_`) do projeto.
- `APP_BASE_URL`: endereço base em que o Streamlit está sendo executado.

A aplicação deve utilizar somente a chave publicável. Uma chave `service_role` ou `sb_secret_` não pode ser usada no cliente da aplicação porque contorna o RLS.

Para desenvolvimento local, use `APP_BASE_URL = "http://localhost:8501"`.

## 2. URL de retorno da autenticação

No painel Supabase, abra **Authentication > URL Configuration**.

- Configure `Site URL` para `http://localhost:8501` durante os testes locais.
- Em `Redirect URLs`, adicione `http://localhost:8501/**`.
- Ao publicar a aplicação, adicione também a URL HTTPS definitiva da hospedagem e atualize `APP_BASE_URL` com essa URL.

O aplicativo envia `cd_action=signup` ou `cd_action=recovery` como parâmetro de retorno. O `token_hash` do Supabase será validado pela aplicação com `verify_otp`.

## 3. SMTP próprio no plano Free

Projetos Free criados a partir de 3 de junho de 2026 não podem editar os modelos de e-mail enquanto utilizam o SMTP padrão do Supabase. Para personalizar os links e enviar a destinatários externos, configure um SMTP próprio. Isso é permitido no plano Free.

Uma opção para testes, caso você tenha uma conta Gmail pessoal compatível, é o SMTP do Gmail:

- Host: `smtp.gmail.com`
- Porta: `587`
- Segurança: TLS/STARTTLS
- Usuário: endereço Gmail completo
- Senha: senha de app do Google (não é a senha normal da conta)
- Remetente: o mesmo endereço Gmail autenticado
- Nome do remetente: `ConectaDesk IA`

A senha de app exige verificação em duas etapas na Conta Google. Algumas contas de trabalho/escola, contas com Proteção Avançada ou configurações específicas podem não disponibilizar essa opção. Nesse caso, escolha outro provedor SMTP compatível; não desative proteções da conta para contornar a restrição.

Para configurar:

1. No Google, habilite verificação em duas etapas, se ainda não estiver ativa.
2. Gere uma senha de app específica para o ConectaDesk IA, se essa opção estiver disponível.
3. No Supabase, abra **Authentication > SMTP Settings** (o nome pode aparecer como SMTP Settings / Custom SMTP).
4. Habilite o SMTP personalizado e informe os dados acima.
5. Salve as configurações.

Nunca compartilhe a senha de app no chat, no código ou no GitHub. Digite-a somente no painel seguro do Supabase.

## 4. Modelos de e-mail

Depois de ativar o SMTP próprio, abra **Authentication > Email Templates**.

### Confirm signup

Assunto sugerido: `Confirme seu cadastro no ConectaDesk IA`

Corpo HTML:

```html
<h2>Bem-vindo ao ConectaDesk IA</h2>
<p>Recebemos seu pedido de cadastro.</p>
<p>Para confirmar seu endereço de e-mail, clique no link abaixo:</p>
<p>
  <a href="{{ .RedirectTo }}&amp;token_hash={{ .TokenHash }}&amp;type=email">
    Confirmar meu e-mail
  </a>
</p>
<p>Se você não solicitou este cadastro, ignore esta mensagem.</p>
```

### Reset Password

Assunto sugerido: `Redefina sua senha do ConectaDesk IA`

Corpo HTML:

```html
<h2>Redefinição de senha</h2>
<p>Recebemos uma solicitação para alterar a senha da sua conta.</p>
<p>Para escolher uma nova senha, clique no link abaixo:</p>
<p>
  <a href="{{ .RedirectTo }}&amp;token_hash={{ .TokenHash }}&amp;type=recovery">
    Criar nova senha
  </a>
</p>
<p>Se você não solicitou essa alteração, ignore esta mensagem.</p>
```

Os parâmetros `type=email` e `type=recovery` são necessários. O app valida o `token_hash` por `client.auth.verify_otp`. Os tokens são de uso único; não copie links de confirmação para registros nem os compartilhe.

## 5. Provedor de autenticação

Em **Authentication > Sign In / Providers > Email**:

- Mantenha o provedor Email habilitado.
- Mantenha a criação de novas contas habilitada.
- Mantenha `Confirm email` habilitado.

## 6. Banco de perfis

O script `database/schema.sql` já foi executado no projeto Supabase. Ele cria:

- `public.profiles`, associada a `auth.users`;
- política RLS para cada pessoa ler somente o próprio perfil;
- gatilho que cria automaticamente o perfil com papel `user`.

A atribuição de `attendant` e `admin` é administrativa e não aparece no cadastro público.

## 7. Configuração local do Streamlit

1. Dentro de `.streamlit`, copie `secrets.toml.example` para `secrets.toml`.
2. Preencha `SUPABASE_URL` e `SUPABASE_ANON_KEY` com os valores do seu projeto.
3. Mantenha `APP_BASE_URL = "http://localhost:8501"` durante os testes locais.
4. Adicione `GEMINI_API_KEY` com a chave criada no Google AI Studio.
5. Mantenha `GEMINI_MODEL = "gemini-3.5-flash-lite"` para usar o modelo padrão do projeto.
6. Nunca compartilhe esse arquivo nem o envie ao GitHub.

Exemplo (com valores fictícios):

```toml
SUPABASE_URL = "https://seu-projeto.supabase.co"
SUPABASE_ANON_KEY = "sua-chave-publicavel"
APP_BASE_URL = "http://localhost:8501"
GEMINI_API_KEY = "sua-chave-gemini"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

## 8. Primeiro administrador

Após criar e confirmar uma conta pessoal, execute no SQL Editor, substituindo o e-mail:

```sql
update public.profiles
set role = 'admin'
where id = (
    select id from auth.users where email = 'seu-email@exemplo.com'
);
```

Nunca permita que o formulário público determine o papel do usuário.

## 9. Segurança e limitações

- O `token_hash` é um token temporário de uso único recebido pelo link de e-mail.
- A aplicação remove os parâmetros da URL assim que inicia o processamento do retorno.
- Senhas nunca são gravadas em tabelas próprias ou arquivos.
- O cliente Supabase é mantido no `st.session_state` da sessão Streamlit atual.
- A autenticação deve ser testada no mesmo endereço configurado em `APP_BASE_URL` e permitido no Supabase.
- O serviço padrão de e-mail Supabase tem limite baixo e aceita somente destinatários autorizados; SMTP próprio é necessário para envio aos demais endereços.
- O fluxo real de envio/recebimento precisa ser validado no projeto Supabase do usuário; os testes automatizados locais usam respostas simuladas.


## 10. Chat e integração Gemini

A interface autenticada consulta `public.knowledge_articles` com a sessão Supabase do usuário. As políticas RLS continuam ativas; o app não utiliza `service_role` nem ignora as permissões. Apenas artigos ativos são consultados.

Quando um artigo é encontrado com correspondência segura, a aplicação envia o texto do artigo e a pergunta ao modelo configurado. A resposta do Gemini deve se limitar à orientação aprovada e a interface identifica o artigo e a fonte. A pontuação TF-IDF é um indicador de similaridade textual, não uma probabilidade de acerto.

Se não houver correspondência, a aplicação não chama o Gemini e não inventa uma orientação. Se a chamada ao Gemini falhar, é exibido o texto original do artigo como contingência, com aviso explícito. A criação de tickets e o armazenamento permanente do histórico não fazem parte desta etapa.
