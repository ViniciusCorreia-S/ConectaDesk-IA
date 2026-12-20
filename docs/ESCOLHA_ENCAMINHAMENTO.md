# Etapa 3.8 — Encaminhamento com escolha do funcionário

## Objetivo

Permitir que o funcionário decida se deseja enviar à Equipe de Suporte uma pergunta para a qual o ConectaDesk IA não encontrou orientação segura, não conseguiu concluir a geração ou precisou utilizar a resposta original da base como contingência.

## Comportamento

1. A aplicação registra a interação com status `aguardando_confirmacao` e gera o protocolo no banco.
2. O funcionário escolhe entre enviar ou não enviar a solicitação ao suporte.
3. A escolha é validada por `decide_service_request_support` no PostgreSQL.
4. Ao confirmar, o status muda para `encaminhar` e a solicitação passa a aparecer na Central de Suporte.
5. Ao recusar, o status muda para `nao_encaminhado` e o registro permanece somente no histórico do funcionário.
6. Enquanto aguarda decisão, o funcionário pode retornar ao Histórico e decidir depois.

## Segurança

- A RLS permite que a Equipe de Suporte leia somente solicitações enviadas (`encaminhar`, `em_atendimento`, `aguardando_usuario` ou `encerrado`).
- O funcionário mantém acesso ao próprio histórico, inclusive aos registros que ainda aguardam decisão ou que não foram enviados.
- A política de inserção não permite criar diretamente registros em estados que já aparecem na fila.
- A função SQL confere autenticação, propriedade do registro e estado atual antes de aplicar a escolha.
- A função é concedida somente ao papel `authenticated`; não utiliza chave `service_role` na aplicação.

## Estados adicionais

| Estado | Texto na interface | Significado |
|---|---|---|
| `aguardando_confirmacao` | Aguardando sua decisão | Registro privado; ainda não enviado ao suporte. |
| `nao_encaminhado` | Não enviado ao suporte | O funcionário optou por não encaminhar. |

## Aplicar a migração

Após atualizar os arquivos, execute uma única vez no SQL Editor do Supabase o conteúdo de `database/support_choice_migration.sql`. A migração preserva os atendimentos e protocolos existentes.

Depois, confira: 

```sql
select to_regclass('public.service_requests') as tabela;

select policyname, cmd
from pg_policies
where schemaname = 'public'
  and tablename = 'service_requests'
order by policyname;

select routine_name
from information_schema.routines
where routine_schema = 'public'
  and routine_name = 'decide_service_request_support';
```

## Testes

Execute a suíte local com `python -m unittest discover -s tests -v`. Os testes automatizados cobrem a classificação dos cenários que exigem escolha, a gravação inicial como aguardando confirmação e as duas chamadas de decisão. A segurança real deve ser validada com duas contas no Supabase: o funcionário proprietário e outra conta com papel `attendant`.

## Limitações

A decisão é solicitada quando o status de processamento for `encaminhar`, `fallback_base`, `erro_base`, `erro_api` ou `incompleto`. Resultados respondidos normalmente, entradas inválidas e pedidos de esclarecimento não abrem essa escolha.
