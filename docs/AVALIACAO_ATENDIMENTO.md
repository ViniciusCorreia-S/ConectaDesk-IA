# Avaliação da experiência de atendimento

## Objetivo
Permitir que o funcionário avalie um atendimento concluído com nota de 1 a 5 estrelas e comentário opcional.

## Regras
- A avaliação aparece no Histórico somente quando o status do protocolo é `respondido`, `fallback_base` ou `encerrado`.
- Cada protocolo pode receber somente uma avaliação.
- O comentário é opcional e limitado a 1.000 caracteres.
- O funcionário consulta somente as próprias avaliações.
- O administrador pode consultar todas as avaliações para indicadores futuros.
- A equipe de suporte não recebe acesso direto às avaliações nesta etapa.
- As avaliações são imutáveis pela aplicação: não há operações de atualização ou exclusão.

## Banco de dados
Execute `database/service_request_feedback_schema.sql` uma vez no SQL Editor do Supabase, após as migrações das etapas anteriores.

A tabela `service_request_feedback` armazena `request_id`, `user_id`, `rating`, `comment` e `created_at`. A chave única em `request_id` impede avaliações duplicadas. RLS valida a propriedade do protocolo e se o atendimento está concluído.

## Interface
Na seção Histórico, protocolos elegíveis mostram o formulário de avaliação. Após o envio, a nota e o comentário são exibidos como avaliação registrada.

## Testes
Execute `python -m unittest discover -s tests -v`. Os testes automatizados simulam operações do repositório. A validação de RLS e da gravação real exige executar a migração no projeto Supabase configurado.

## Consulta de verificação
Após executar a migração, use:

```sql
select to_regclass('public.service_request_feedback') as tabela_criada;

select policyname, cmd
from pg_policies
where schemaname = 'public'
  and tablename = 'service_request_feedback'
order by policyname;
```

O esperado é a tabela `service_request_feedback` e duas políticas: uma de `SELECT` e outra de `INSERT`.
