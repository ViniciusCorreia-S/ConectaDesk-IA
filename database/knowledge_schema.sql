-- ConectaDesk IA | Base de conhecimento e políticas de acesso
-- Execute este arquivo no SQL Editor do Supabase DEPOIS de schema.sql.
-- Este script não altera a tabela public.profiles nem os usuários existentes.
-- Os artigos antigos (RH001, TI001, FIN001, ADM001 etc.) serão importados
-- em uma etapa posterior; este script cria apenas a estrutura.

-- 1. Tabela de artigos da base de conhecimento.
create table if not exists public.knowledge_articles (
    id text primary key
        check (length(btrim(id)) between 1 and 30),
    departamento text not null
        check (length(btrim(departamento)) > 0),
    assunto text not null
        check (length(btrim(assunto)) > 0),
    palavras_chave text not null
        check (length(btrim(palavras_chave)) > 0),
    pergunta_exemplo text not null
        check (length(btrim(pergunta_exemplo)) > 0),
    resposta text not null
        check (length(btrim(resposta)) > 0),
    fonte text not null
        check (length(btrim(fonte)) > 0),
    ativo boolean not null default true,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

comment on table public.knowledge_articles is
    'Procedimentos organizacionais utilizados pelo atendimento inteligente do ConectaDesk IA.';
comment on column public.knowledge_articles.id is
    'Identificador original do procedimento, por exemplo RH001, TI001, FIN001 ou ADM001.';
comment on column public.knowledge_articles.palavras_chave is
    'Palavras-chave separadas por ponto e vírgula, preservando o formato da base CSV original.';
comment on column public.knowledge_articles.fonte is
    'Documento ou referência de origem do procedimento.';
comment on column public.knowledge_articles.ativo is
    'Quando verdadeiro, o artigo pode ser recuperado pelo atendimento.';

-- 2. Índices para filtros comuns da aplicação.
create index if not exists idx_knowledge_articles_departamento
    on public.knowledge_articles (departamento);

create index if not exists idx_knowledge_articles_ativos
    on public.knowledge_articles (id)
    where ativo = true;

-- 3. Atualização automática do campo updated_at.
create or replace function public.set_knowledge_articles_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.updated_at := now();
    return new;
end;
$$;

drop trigger if exists knowledge_articles_set_updated_at
    on public.knowledge_articles;

create trigger knowledge_articles_set_updated_at
    before update on public.knowledge_articles
    for each row
    execute function public.set_knowledge_articles_updated_at();

-- 4. Segurança: acesso negado por padrão e RLS obrigatória.
alter table public.knowledge_articles enable row level security;

revoke all on table public.knowledge_articles from anon, authenticated;
grant select, insert, update, delete
    on table public.knowledge_articles to authenticated;

-- Usuários e atendentes podem consultar somente artigos ativos.
-- Administradores também podem consultar artigos inativos para gerenciá-los.
drop policy if exists knowledge_articles_select_active_or_admin
    on public.knowledge_articles;

create policy knowledge_articles_select_active_or_admin
    on public.knowledge_articles
    for select
    to authenticated
    using (
        ativo = true
        or exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.role = 'admin'
        )
    );

-- Somente administradores podem cadastrar artigos.
drop policy if exists knowledge_articles_insert_admin
    on public.knowledge_articles;

create policy knowledge_articles_insert_admin
    on public.knowledge_articles
    for insert
    to authenticated
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.role = 'admin'
        )
    );

-- Somente administradores podem editar artigos.
drop policy if exists knowledge_articles_update_admin
    on public.knowledge_articles;

create policy knowledge_articles_update_admin
    on public.knowledge_articles
    for update
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.role = 'admin'
        )
    )
    with check (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.role = 'admin'
        )
    );

-- Somente administradores podem excluir artigos.
drop policy if exists knowledge_articles_delete_admin
    on public.knowledge_articles;

create policy knowledge_articles_delete_admin
    on public.knowledge_articles
    for delete
    to authenticated
    using (
        exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.role = 'admin'
        )
    );

-- 5. Verificações rápidas após a execução (executar separadamente, se desejado):
-- select to_regclass('public.knowledge_articles') as tabela_criada;
-- select count(*) from public.knowledge_articles; -- deve retornar 0 antes da importação.
-- select policyname, cmd from pg_policies
-- where schemaname = 'public' and tablename = 'knowledge_articles'
-- order by policyname;
