# Dúvidas sem resposta

## Objetivo

Identificar perguntas que não encontraram artigo adequado na recuperação inicial, agrupar ocorrências textualmente semelhantes e permitir que o administrador registre uma decisão de revisão. A aplicação **não cria nem publica artigos automaticamente**.

## Funcionamento

1. A aplicação grava `processing_status`, que preserva o resultado original da recuperação antes da escolha do funcionário sobre o envio ao suporte.
2. A análise considera somente registros cujo `processing_status` original seja `encaminhar` (recuperação sem correspondência).
3. Erros de consulta à base, erros da API, respostas incompletas, perguntas inválidas e perguntas que pediram esclarecimento não são classificados como lacunas.
4. Uma pergunta que não foi enviada ao suporte continua sendo uma evidência legítima de falta de orientação; a decisão do funcionário não altera o resultado original da recuperação.
5. Perguntas são agrupadas por similaridade lexical Jaccard, com pequenas equivalências explícitas de vocabulário. Isso não é busca semântica e não garante equivalência de significado. O administrador deve conferir os exemplos.
6. Antes de exibir uma sugestão, cada pergunta é consultada novamente contra os artigos atualmente ativos. Se um artigo novo já resolver a pergunta, ela deixa de aparecer como lacuna aberta.
7. O administrador pode marcar a revisão como `pendente`, `em_analise`, `artigo_cadastrado` ou `descartada`, além de registrar uma observação.

## Dados e segurança

- `service_requests.processing_status`: resultado inicial da recuperação, sem substituir o estado atual do atendimento.
- `knowledge_gap_reviews`: histórico da decisão administrativa por grupo, sem armazenar dados de identidade do funcionário.
- Somente `admin` pode consultar e revisar as sugestões, protegido pela RLS.
- A consulta carrega somente identificador interno, pergunta, departamento, resultado original, estado atual e data. Nome e e-mail do funcionário não são carregados para a análise.
- E-mails e sequências numéricas longas são mascarados nos exemplos apresentados.
- Nenhum artigo é criado, editado ou publicado nesta etapa.

## Migração Supabase

Execute uma única vez `database/knowledge_gaps_migration.sql` no SQL Editor do Supabase, depois das migrações das etapas 3.6 a 3.10. A migração:

- adiciona `processing_status` à tabela `service_requests`;
- preenche com `encaminhar` somente registros antigos cujo estado atual já seja exatamente `encaminhar` (não infere estados antigos ambíguos);
- cria `knowledge_gap_reviews` e os índices;
- configura RLS para leitura, inserção e atualização somente por administradores;
- não concede exclusão da revisão e não modifica artigos, usuários, protocolos ou mensagens.

Registros antigos que estavam `aguardando_confirmacao` ou possuíam outro estado não recebem uma inferência retroativa; o resultado original não foi persistido nas etapas anteriores e não pode ser recuperado com segurança. Eles passam a ser analisados corretamente nas novas solicitações.

## Validação

1. Execute os testes locais com `python -m unittest discover -s tests -v`.
2. Execute a migração SQL no Supabase.
3. Entre com uma conta `admin`, abra `Dashboard` e confira `Dúvidas sem resposta`.
4. Gere duas perguntas sem correspondência e textualmente semelhantes; confirme que aparecem agrupadas.
5. Gere uma pergunta que resulte em erro de API ou entrada inválida; confirme que não aparece como lacuna.
6. Marque um grupo como `Em análise` e salve uma observação; atualize o painel e confirme a persistência.
7. Entre com `user` e `attendant`; a seção não deve estar disponível e a RLS não deve permitir consultar `knowledge_gap_reviews`.
8. Quando um artigo ativo passar a responder uma pergunta, atualize as lacunas; o grupo resolvido deverá deixar de aparecer como lacuna aberta.

## Limitações

- O agrupamento é lexical; perguntas semanticamente equivalentes com vocabulários muito diferentes podem ficar em grupos separados.
- A análise considera até 20.000 solicitações por execução, com paginação.
- O status `artigo_cadastrado` é uma marca administrativa; a inclusão real do artigo será tratada na etapa de Gestão de Artigos.

### Verificação pós-migração

Execute no SQL Editor após a migração:

```sql
select column_name
from information_schema.columns
where table_schema = 'public'
  and table_name = 'service_requests'
  and column_name = 'processing_status';

select to_regclass('public.knowledge_gap_reviews') as tabela_revisoes;

select policyname, cmd
from pg_policies
where schemaname = 'public'
  and tablename = 'knowledge_gap_reviews'
order by policyname;
```

Resultado esperado: coluna `processing_status`, tabela `knowledge_gap_reviews` e três políticas (`SELECT`, `INSERT` e `UPDATE`) restritas ao perfil `admin`.
