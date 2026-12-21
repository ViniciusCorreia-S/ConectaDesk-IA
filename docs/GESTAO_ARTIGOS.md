# Gestão de Artigos e Orientações

## Objetivo

Disponibilizar uma área administrativa para cadastrar, pesquisar, editar, ativar e desativar os artigos da base de conhecimento sem acessar diretamente o SQL Editor.

## Funcionalidades

- Cadastro de artigos nos departamentos Recursos Humanos, Tecnologia da Informação, Financeiro e Administrativo.
- Geração automática de identificadores por departamento (`RH004`, `TI004`, `FIN004`, `ADM004` etc.).
- Edição dos campos de conteúdo sem alterar o identificador original.
- Pesquisa por identificador, departamento, assunto, palavras-chave e pergunta de exemplo.
- Filtros por departamento e situação (todos, ativos ou inativos).
- Ativação e desativação sem exclusão física do registro.
- Ação para iniciar um cadastro a partir de uma sugestão em Lacunas de conhecimento.
- Quando o cadastro originar de uma lacuna, a revisão relacionada será marcada como `artigo_cadastrado` após a criação do artigo.

## Regras de funcionamento

Somente o perfil `admin` pode acessar a área e executar alterações. A aplicação usa a sessão Supabase autenticada e as políticas RLS existentes. A função `create_knowledge_article` gera o identificador e insere o artigo na mesma transação, com bloqueio por departamento para evitar colisões de IDs em cadastros concorrentes.

A aplicação não oferece exclusão. A migração também revoga o privilégio `DELETE` de `authenticated` e remove a política de exclusão administrativa. Artigos inativos permanecem armazenados, mas `search_knowledge_base` consulta somente artigos ativos.

## Campos do artigo

- Departamento
- Assunto
- Palavras-chave separadas por ponto e vírgula
- Pergunta de exemplo
- Resposta / procedimento aprovado
- Fonte documental
- Situação (ativo/inativo)

O identificador é gerado pelo banco e não pode ser editado no formulário.

## Migração Supabase

Execute uma única vez `database/knowledge_admin_migration.sql` no SQL Editor do Supabase, após as migrações anteriores. A migração não recria nem altera os 12 artigos existentes. Ela cria a função segura de cadastro e remove a possibilidade de exclusão por clientes autenticados.

Verificações recomendadas:

```sql
select to_regprocedure(
  'public.create_knowledge_article(text,text,text,text,text,text,boolean)'
) as funcao_cadastro;

select has_table_privilege('authenticated', 'public.knowledge_articles', 'DELETE')
  as authenticated_pode_excluir;

select policyname, cmd
from pg_policies
where schemaname = 'public'
  and tablename = 'knowledge_articles'
order by policyname;
```

Esperado: a função é encontrada, `authenticated_pode_excluir` é `false`, e permanecem as políticas de leitura, inserção e atualização para administradores (além da leitura de artigos ativos para os demais perfis).

## Testes

Os testes automatizados cobrem validação dos campos, departamentos permitidos, limites de tamanho, acesso restrito a administradores, listagem com filtros, cadastro via função SQL, edição, desativação sem exclusão e tratamento seguro de erros.

Os testes locais usam clientes simulados. O cadastro e as permissões reais precisam ser validados na aplicação conectada ao projeto Supabase.
