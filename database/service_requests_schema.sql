-- Registro de atendimentos e protocolos

-- Sequência usada para gerar protocolos únicos.
create sequence if not exists public.service_request_protocol_seq;
grant usage, select on sequence public.service_request_protocol_seq to authenticated;

-- Tabela de atendimentos.
create table if not exists public.service_requests (
    id uuid primary key default gen_random_uuid(),
    protocolo text not null unique default (
        'CD-' ||
        to_char(now() at time zone 'America/Bahia', 'YYYYMMDD') || '-' ||
        lpad(nextval('public.service_request_protocol_seq')::text, 6, '0')
    ),
    user_id uuid not null default auth.uid()
        references auth.users(id) on delete cascade,
    pergunta text not null
        check (length(btrim(pergunta)) between 1 and 5000),
    resposta text not null default '',
    status text not null
        check (status in (
            'respondido',
            'fallback_base',
            'encaminhar',
            'esclarecer',
            'erro_base',
            'erro_api',
            'incompleto',
            'entrada_invalida'
        )),
    departamento text,
    artigo_id text references public.knowledge_articles(id) on delete set null,
    fonte text,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

comment on table public.service_requests is
    'Histórico persistente de perguntas e respostas do ConectaDesk IA.';
comment on column public.service_requests.protocolo is
    'Identificador amigável gerado no banco, no formato CD-AAAAMMDD-NNNNNN.';
comment on column public.service_requests.user_id is
    'Conta autenticada que originou o atendimento.';
comment on column public.service_requests.status is
    'Estado do processamento; encaminhar indica necessidade de atendimento humano.';

-- Índices para consultar o histórico por usuário e data.
create index if not exists idx_service_requests_user_created
    on public.service_requests (user_id, created_at desc);
create index if not exists idx_service_requests_status_created
    on public.service_requests (status, created_at desc);

create or replace function public.set_service_requests_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
    new.updated_at := now();
    return new;
end;
$$;

drop trigger if exists service_requests_set_updated_at
    on public.service_requests;
create trigger service_requests_set_updated_at
    before update on public.service_requests
    for each row
    execute function public.set_service_requests_updated_at();

-- RLS: cada funcionário vê somente os próprios registros.
-- Atendentes e administradores podem consultar todos para a futura fila de atendimento.
alter table public.service_requests enable row level security;
revoke all on table public.service_requests from anon, authenticated;
grant select, insert on table public.service_requests to authenticated;

drop policy if exists service_requests_select_owner_or_support
    on public.service_requests;
create policy service_requests_select_owner_or_support
    on public.service_requests
    for select
    to authenticated
    using (
        user_id = (select auth.uid())
        or exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.role in ('attendant', 'admin')
        )
    );

drop policy if exists service_requests_insert_owner
    on public.service_requests;
create policy service_requests_insert_owner
    on public.service_requests
    for insert
    to authenticated
    with check (user_id = (select auth.uid()));
