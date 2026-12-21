# Painel de Gestão e Indicadores

## Objetivo

Disponibilizar ao perfil `admin` uma visão consolidada dos atendimentos, da atuação da IA, da fila da Equipe de Suporte e das avaliações dos funcionários. Os dados são consultados no Supabase; não são utilizados números de demonstração.

## Acesso

- `user`: Chat e Histórico.
- `attendant`: Chat e Central de Suporte.
- `admin`: Visão Geral, Chat e Central de Suporte.

A interface apresenta a Visão Geral somente para `admin`. O repositório também verifica o papel antes de executar as consultas, e a segurança efetiva dos dados permanece nas políticas RLS do Supabase.

## Indicadores

- **Total de solicitações:** todos os protocolos criados no período selecionado.
- **Respostas concluídas pela IA:** registros com status `respondido`.
- **Orientações apresentadas do artigo:** registros com status `fallback_base`, quando o sistema apresenta o texto aprovado do artigo em vez de uma resposta concluída pelo Gemini.
- **Enviadas ao suporte:** registros encaminhados, em atendimento, aguardando resposta do funcionário ou encerrados pela equipe.
- **Média das avaliações:** média aritmética das notas válidas (1 a 5) registradas no período de envio da avaliação.
- **Aguardando suporte:** registros com status `encaminhar`.
- **Em atendimento:** registros com status `em_atendimento` ou `aguardando_usuario`.
- **Concluídas:** respostas `respondido`, orientações `fallback_base` e atendimentos humanos `encerrado`.
- **Aguardando decisão:** registros com status `aguardando_confirmacao`.
- **Não enviadas ao suporte:** registros com status `nao_encaminhado`.

As visualizações adicionais mostram volume por departamento, evolução no tempo, distribuição das notas e até dez atividades recentes. A tabela de atividades não exibe perguntas, nomes ou e-mails, apenas código, departamento, situação e data.

## Períodos

O painel oferece últimos 7 dias, últimos 30 dias, últimos 90 dias e todo o período. Os dados são filtrados no Supabase pela data de criação das solicitações e pela data de envio das avaliações.

A tendência é agrupada por dia (7 dias), semana (30/90 dias) ou mês (todo o período), usando o fuso `America/Bahia`.

## Segurança e migração

A migração `database/admin_dashboard_read_policy.sql` substitui a política de leitura de `service_requests`:

- o proprietário continua lendo somente seus próprios registros;
- `attendant` continua lendo apenas solicitações encaminhadas à Equipe de Suporte;
- `admin` passa a ler todos os registros para calcular indicadores completos, inclusive perguntas aguardando decisão ou não encaminhadas.

A tabela `service_request_feedback` já possui política RLS que permite leitura ao proprietário ou ao administrador; por isso, não é necessária uma nova migração para avaliações.

A migração altera somente a política `SELECT` de `service_requests`. Não altera linhas, protocolos, mensagens, avaliações, funções de atendimento ou perfis.

## Limitações conhecidas

- A consulta usa paginação de até 20.000 registros por tabela. Para um volume superior, o repositório solicita restringir o período ou evoluir para agregações SQL específicas.
- O painel atualiza os indicadores ao abrir a seção ou usar o botão **Atualizar**; não é um painel de atualização em tempo real.
- Os indicadores são descritivos. Não representam causalidade nem garantem qualidade da resposta; as avaliações são opiniões dos funcionários.
- Nenhuma pergunta, comentário ou dado pessoal é exibido na tabela de atividades recentes.

## Testes

A suíte automatizada contempla autorização de acesso, leitura de solicitações e avaliações, paginação, filtro temporal, tratamento de erro, métricas de status, departamentos, satisfação e tendências. Os testes locais usam clientes simulados. A leitura real e a RLS devem ser validadas no Supabase depois da migração.
