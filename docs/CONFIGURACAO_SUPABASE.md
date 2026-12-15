# Configuração do Supabase — ConectaDesk IA

## Credenciais necessárias

- `SUPABASE_URL`: URL HTTPS do projeto.
- `SUPABASE_ANON_KEY`: chave publicável/anon do projeto.

A aplicação deve utilizar somente a chave publicável. Uma chave `service_role` ou `sb_secret_` não pode ser usada no cliente da aplicação porque contorna o RLS.

## Banco de perfis

Execute `database/schema.sql` no SQL Editor. O script cria:

- `public.profiles`, associada a `auth.users`;
- política RLS para cada pessoa ler somente o próprio perfil;
- gatilho que cria automaticamente o perfil com papel `user`.

A atribuição de `attendant` e `admin` é administrativa e não aparece no cadastro público.

## Modelos de e-mail

O projeto utiliza códigos OTP para evitar depender de leitura de fragmentos da URL dentro do Streamlit. Na confirmação de cadastro, o código é validado com o tipo `email`; na redefinição, com o tipo `recovery`. Na confirmação de cadastro, o código é validado com o tipo de e-mail `email`; na redefinição, com o tipo `recovery`.

Em `Authentication > Email Templates`:

- `Confirm signup`: inclua `{{ .Token }}` no conteúdo enviado;
- `Reset password`: inclua `{{ .Token }}` no conteúdo enviado.

Depois, configure o provedor de e-mail e seus limites. Para testes, o serviço padrão pode atender, mas tem limites reduzidos. Para implantação com usuários reais, configure SMTP próprio.

## Primeiro administrador

Após criar e confirmar uma conta pessoal, execute no SQL Editor:

```sql
update public.profiles
set role = 'admin'
where id = (
    select id from auth.users where email = 'seu-email@exemplo.com'
);
```

Nunca permita que o formulário público determine o papel do usuário.
