-- Identificação de lacunas na base de conhecimento

-- Preserva o resultado da recuperação antes da escolha posterior do funcionário.
alter table public.service_requests
    add column if not exists processing_status text;

-- Registros antigos em outros estados não são inferidos, pois poderiam representar
-- falha de API, resposta incompleta ou fallback de artigo.
update public.service_requests
set processing_status = 'encaminhar'
where processing_status is null
  and status = 'encaminhar';

create index if not exists idx_service_requests_processing_status_created
    on public.service_requests (processing_status, created_at asc);

comment on column public.service_requests.processing_status is
    'Resultado original do processamento/recuperação, preservado antes da decisão do funcionário sobre envio ao suporte.';

-- Tabela administrativa para acompanhar análise de sugestões.
create table if not exists public.knowledge_gap_reviews (
    group_key text primary key
        check (group_key ~ '^[0-9a-f]{64}$'),
    canonical_question text not null
        check (length(btrim(canonical_question)) between 1 and 1000),
    status text not null default 'pendente'
        check (status in ('pendente', 'em_analise', 'artigo_cadastrado', 'descartada')),
    admin_note text
        check (admin_note is null or length(admin_note) <= 1000),
    reviewed_by uuid references public.profiles(id) on delete set null,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

comment on table public.knowledge_gap_reviews is
    'Revisões administrativas de grupos de perguntas sem correspondência na base; não cria artigos automaticamente.';

create index if not exists idx_knowledge_gap_reviews_status_updated
    on public.knowledge_gap_reviews (status, updated_at desc);

create or replace function public.set_knowledge_gap_reviews_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.updated_at := now();
    return new;
end;
$$;

drop trigger if exists knowledge_gap_reviews_set_updated_at
    on public.knowledge_gap_reviews;
create trigger knowledge_gap_reviews_set_updated_at
    before update on public.knowledge_gap_reviews
    for each row
    execute function public.set_knowledge_gap_reviews_updated_at();

-- Somente administradores consultam e revisam as sugestões.
alter table public.knowledge_gap_reviews enable row level security;
revoke all on table public.knowledge_gap_reviews from anon, authenticated;
grant select, insert, update on table public.knowledge_gap_reviews to authenticated;

drop policy if exists knowledge_gap_reviews_select_admin
    on public.knowledge_gap_reviews;
create policy knowledge_gap_reviews_select_admin
    on public.knowledge_gap_reviews
    for select
    to authenticated
    using (
        exists (
            select 1 from public.profiles p
            where p.id = (select auth.uid()) and p.role = 'admin'
        )
    );

drop policy if exists knowledge_gap_reviews_insert_admin
    on public.knowledge_gap_reviews;
create policy knowledge_gap_reviews_insert_admin
    on public.knowledge_gap_reviews
    for insert
    to authenticated
    with check (
        reviewed_by = (select auth.uid())
        and exists (
            select 1 from public.profiles p
            where p.id = (select auth.uid()) and p.role = 'admin'
        )
    );

drop policy if exists knowledge_gap_reviews_update_admin
    on public.knowledge_gap_reviews;
create policy knowledge_gap_reviews_update_admin
    on public.knowledge_gap_reviews
    for update
    to authenticated
    using (
        exists (
            select 1 from public.profiles p
            where p.id = (select auth.uid()) and p.role = 'admin'
        )
    )
    with check (
        reviewed_by = (select auth.uid())
        and exists (
            select 1 from public.profiles p
            where p.id = (select auth.uid()) and p.role = 'admin'
        )
    );