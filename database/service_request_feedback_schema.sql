-- Avaliação da experiência de atendimento

create table if not exists public.service_request_feedback (
    id uuid primary key default gen_random_uuid(),
    request_id uuid not null unique
        references public.service_requests(id) on delete cascade,
    user_id uuid not null default auth.uid()
        references auth.users(id) on delete cascade,
    rating smallint not null check (rating between 1 and 5),
    comment text check (comment is null or length(btrim(comment)) <= 1000),
    created_at timestamptz not null default now()
);

comment on table public.service_request_feedback is
    'Avaliações únicas enviadas pelo funcionário para atendimentos concluídos no ConectaDesk IA.';
comment on column public.service_request_feedback.rating is
    'Nota de satisfação de 1 a 5 estrelas.';
comment on column public.service_request_feedback.comment is
    'Comentário opcional do funcionário, limitado a 1.000 caracteres.';

create index if not exists idx_service_request_feedback_user_created
    on public.service_request_feedback (user_id, created_at desc);

alter table public.service_request_feedback enable row level security;
revoke all on table public.service_request_feedback from anon, authenticated;
grant select, insert on table public.service_request_feedback to authenticated;

drop policy if exists service_request_feedback_select_owner_or_admin
    on public.service_request_feedback;
create policy service_request_feedback_select_owner_or_admin
    on public.service_request_feedback
    for select
    to authenticated
    using (
        user_id = (select auth.uid())
        or exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.role = 'admin'
        )
    );

drop policy if exists service_request_feedback_insert_completed_owner
    on public.service_request_feedback;
create policy service_request_feedback_insert_completed_owner
    on public.service_request_feedback
    for insert
    to authenticated
    with check (
        user_id = (select auth.uid())
        and exists (
            select 1
            from public.service_requests as sr
            where sr.id = request_id
              and sr.user_id = (select auth.uid())
              and sr.status in ('respondido', 'fallback_base', 'encerrado')
        )
    );