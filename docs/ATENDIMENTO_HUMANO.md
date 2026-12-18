# Central de Suporte

## Objetivo

Criar um fluxo simples para que solicitações que não puderam ser respondidas com segurança pelas orientações cadastradas sejam acompanhadas pela Equipe de Suporte, respondidas e concluídas sem que o funcionário precise abrir outra solicitação ou repetir o que já informou.

## O que foi implementado

- Área `Central de Suporte`, visível aos perfis técnicos `attendant` e `admin`.
- Lista `Solicitações Recebidas` com as solicitações que precisam de acompanhamento.
- Nome do funcionário preenchido a partir do perfil no banco.
- Atribuição atômica do atendimento, com bloqueio de linha no PostgreSQL.
- Mensagens persistentes associadas ao Código do atendimento, com autor e data.
- Informações adicionais enviadas pelo funcionário a partir de `Histórico`.
- Respostas da Equipe de Suporte na mesma solicitação.
- `Resumo da conversa` gerado pelo Gemini ao iniciar o atendimento, usando `store=False`.
- Conclusão segura da solicitação, preservando todo o histórico.
- Operações de alteração realizadas por funções PostgreSQL `SECURITY DEFINER`, com `search_path` vazio e validação de `auth.uid()` e papel em `public.profiles`.

## Nomenclatura apresentada na aplicação

| Texto exibido | Identificador técnico mantido |
|---|---|
| `Chat` | Área de conversa com o assistente |
| `Histórico` | Histórico do funcionário |
| `Equipe de Suporte` | Papel `attendant` |
| `Central de Suporte` | Área para os papéis `attendant` e `admin` |
| `Solicitações Recebidas` | Lista de solicitações abertas |
| `Código do atendimento` | Campo `protocolo` |
| `Atender solicitação` | Operação `claim_service_request` |
| `Resumo da conversa` | Campo `resumo_atendimento` |
| `Concluir solicitação` | Operação `close_service_request` |

Os identificadores internos de papéis e estados não foram alterados.

## Modelo de estados

| Estado interno | Texto exibido ao funcionário | Significado |
|---|---|---|
| `encaminhar` | Aguardando a Equipe de Suporte | Aguardando alguém assumir a solicitação. |
| `em_atendimento` | Em atendimento pela Equipe de Suporte | Solicitação assumida ou complementada pelo funcionário. |
| `aguardando_usuario` | Aguardando sua resposta | A Equipe de Suporte enviou uma mensagem e aguarda retorno. |
| `encerrado` | Concluído | Solicitação finalizada. |

Os demais estados (`respondido`, `fallback_base`, `esclarecer`, `erro_base`, `erro_api`, `incompleto` e `entrada_invalida`) continuam aceitos e recebem rótulos amigáveis na interface.

## Banco de dados e segurança

O arquivo `database/human_support_schema.sql` é uma migração incremental. Ele não recria a tabela `service_requests`, não substitui Códigos de atendimento e não altera os artigos da base de conhecimento.

A migração adiciona:

- `solicitante_nome`, `assigned_to`, `assigned_at`, `resumo_atendimento`, `closed_at` e `closed_by` em `service_requests`;
- tabela `service_request_messages` para a conversa;
- políticas RLS de leitura das mensagens conforme a visibilidade da solicitação;
- funções `claim_service_request`, `post_service_request_message`, `save_service_request_summary` e `close_service_request`.

Não há permissão direta de `UPDATE` ou `DELETE` para o papel `authenticated` na tabela de solicitações. As funções validam o perfil e, quando aplicável, se a pessoa da Equipe de Suporte é responsável pela solicitação.

## Instalação

1. Faça backup lógico ou confirme que a migração está aplicada.
2. Execute `database/human_support_schema.sql` uma vez no SQL Editor do Supabase. O script foi escrito para permitir nova execução sem duplicar colunas, tabela, índices, triggers, policies ou funções.
3. Promova uma segunda conta confirmada para o papel técnico `attendant` usando uma operação administrativa no Supabase:

```sql
update public.profiles
set role = 'attendant'
where id = (
    select id from auth.users where email = 'email-da-conta-de-suporte@exemplo.com'
);
```

4. Saia da aplicação e entre novamente com essa conta. Na interface, o perfil será exibido como `Equipe de Suporte`.

## Testes funcionais

1. Como `user` (Funcionário), abra `Chat` e envie uma pergunta que não corresponda aos artigos ativos. A aplicação deve criar um Código do atendimento com estado interno `encaminhar`.
2. Entre como `attendant` (Equipe de Suporte), abra `Central de Suporte` e consulte `Solicitações Recebidas`.
3. Selecione `Atender solicitação` e verifique o `Resumo da conversa`. Caso o resumo não esteja disponível, confirme que a pergunta original e as mensagens continuam acessíveis.
4. Envie uma mensagem para o funcionário e verifique o estado interno `aguardando_usuario`.
5. Volte como `user`, abra `Histórico`, leia a mensagem e envie uma informação adicional. O estado volta a `em_atendimento`.
6. Retorne como a pessoa responsável da Equipe de Suporte, envie a resposta final e selecione `Concluir solicitação`.
7. Como `user`, confirme que o Código do atendimento aparece como `Concluído` e que todo o histórico permanece acessível.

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

- As solicitações são atualizadas ao abrir a tela ou pelo botão `Atualizar solicitações`; ainda não há notificação em tempo real nem envio automático de e-mail.
- A IA prepara o resumo para apoiar a Equipe de Suporte, mas não toma decisões nem conclui solicitações.
- O resumo não substitui a leitura da pergunta original e das mensagens.
- O resumo é enviado ao Gemini com `store=False`; ainda assim, o uso de dados reais deve respeitar as regras de privacidade aplicáveis e as condições do provedor. O projeto acadêmico deve continuar utilizando dados fictícios.
- A etapa implementa atribuição por ação `Atender solicitação`. Reatribuição administrativa, SLA e relatórios de produtividade serão tratados em evolução posterior.
