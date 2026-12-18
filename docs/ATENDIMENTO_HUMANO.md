# Fila e atendimento humano

## Objetivo

Criar um fluxo simples para que solicitações que não puderam ser respondidas com segurança pela base de conhecimento sejam assumidas por um atendente, respondidas e encerradas sem que o funcionário precise criar outro protocolo.

## O que foi implementado

- Fila visível aos perfis `attendant` e `admin`.
- Nome do solicitante preenchido a partir do perfil no banco.
- Atribuição atômica do protocolo com bloqueio de linha no PostgreSQL.
- Mensagens persistentes associadas ao protocolo, com autor e data.
- Complementos enviados pelo funcionário a partir de `Meus atendimentos`.
- Respostas do atendente no mesmo protocolo.
- Resumo interno da solicitação gerado pelo Gemini ao assumir o protocolo, usando `store=False`.
- Encerramento seguro do atendimento.
- Operações de alteração realizadas por funções PostgreSQL `SECURITY DEFINER`, com `search_path` vazio e validação de `auth.uid()` e papel em `public.profiles`.

## Modelo de estados

| Estado | Significado |
|---|---|
| `encaminhar` | Aguardando atendente assumir. |
| `em_atendimento` | Chamado assumido ou complementado pelo funcionário. |
| `aguardando_usuario` | Atendente respondeu e aguarda complemento do funcionário. |
| `encerrado` | Atendimento concluído. |

Os demais estados da Etapa 3.6 (`respondido`, `fallback_base`, `esclarecer`, `erro_base`, `erro_api`, `incompleto` e `entrada_invalida`) continuam aceitos.

## Banco de dados e segurança

O arquivo `database/human_support_schema.sql` é uma migração incremental. Ele não recria a tabela `service_requests`, não substitui protocolos e não altera os artigos da base de conhecimento.

A migração adiciona:

- `solicitante_nome`, `assigned_to`, `assigned_at`, `resumo_atendimento`, `closed_at` e `closed_by` em `service_requests`;
- tabela `service_request_messages` para a conversa;
- políticas RLS de leitura das mensagens conforme a visibilidade do protocolo;
- funções `claim_service_request`, `post_service_request_message`, `save_service_request_summary` e `close_service_request`.

Não há permissão direta de `UPDATE` ou `DELETE` para o papel `authenticated` na tabela de solicitações. As funções validam o perfil e, quando aplicável, se o atendente é o responsável pelo protocolo.

## Instalação

1. Faça backup lógico ou confirme que a migração da Etapa 3.6 está aplicada.
2. Execute `database/human_support_schema.sql` uma vez no SQL Editor do Supabase. O script foi escrito para permitir nova execução sem duplicar colunas, tabela, índices, triggers, policies ou funções.
3. Promova uma segunda conta confirmada para `attendant` usando uma operação administrativa no Supabase:

```sql
update public.profiles
set role = 'attendant'
where id = (
    select id from auth.users where email = 'email-da-conta-de-atendente@exemplo.com'
);
```

4. Saia da aplicação e entre novamente com a conta de atendente para atualizar o perfil de sessão.

## Testes funcionais

1. Como `user`, faça uma pergunta que não corresponda a nenhum dos artigos ativos. A aplicação deve criar um protocolo com estado `encaminhar`.
2. Como `attendant`, abra a fila e assuma o protocolo.
3. Verifique o resumo interno da IA ou, quando indisponível, confirme que a pergunta original continua visível.
4. Envie uma resposta como atendente e verifique o estado `aguardando_usuario`.
5. Volte como `user`, abra `Meus atendimentos`, leia a mensagem e envie um complemento. O estado volta a `em_atendimento`.
6. Retorne como o atendente responsável, envie a resposta final e encerre o protocolo.
7. Como `user`, confirme que o protocolo aparece como `encerrado` e que todo o histórico permanece acessível.

## Validação SQL

```sql
select to_regclass('public.service_request_messages') as tabela_mensagens;

select column_name, data_type
from information_schema.columns
where table_schema = 'public'
  and table_name = 'service_requests'
  and column_name in (
    'solicitante_nome', 'assigned_to', 'assigned_at',
    'resumo_atendimento', 'closed_at', 'closed_by'
  )
order by column_name;

select routine_name
from information_schema.routines
where routine_schema = 'public'
  and routine_name in (
    'claim_service_request',
    'post_service_request_message',
    'save_service_request_summary',
    'close_service_request'
  )
order by routine_name;

select tablename, policyname, cmd
from pg_policies
where schemaname = 'public'
  and tablename in ('service_requests', 'service_request_messages')
order by tablename, policyname;
```

## Limitações

- A fila é atualizada por recarga ou pelo botão **Atualizar fila**; não há notificação em tempo real nem e-mail.
- A IA resume o conteúdo para ajudar o atendente, mas não toma decisões sobre a solicitação nem encerra chamados.
- O resumo não substitui a leitura da pergunta original e das mensagens.
- O resumo é enviado ao Gemini com `store=False`; ainda assim, o uso de dados reais deve respeitar as regras de privacidade aplicáveis e as condições do provedor. O projeto acadêmico deve continuar utilizando dados fictícios.
- A etapa implementa atribuição por ação do atendente (assumir). Reatribuição administrativa, SLA e relatórios de produtividade serão tratados em evolução posterior.
