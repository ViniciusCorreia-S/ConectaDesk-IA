-- Registro de ciencia do Aviso de Privacidade (LGPD)
-- Versao inicial: 1.0

begin;

-- 1. Registro minimo da ciencia do aviso.
create table if not exists public.privacy_notice_acknowledgements (
    id bigint generated always as identity primary key,
    user_id uuid not null references auth.users(id) on delete cascade,
    notice_version text not null
        check (length(btrim(notice_version)) between 1 and 30),
    acknowledged_at timestamptz not null default now(),
    constraint privacy_notice_acknowledgements_user_version_key
        unique (user_id, notice_version)
);

comment on table public.privacy_notice_acknowledgements is
    'Registra a versao do Aviso de Privacidade apresentada e declarada como lida no cadastro do ConectaDesk IA.';
comment on column public.privacy_notice_acknowledgements.notice_version is
    'Versao do aviso apresentada no momento do cadastro.';
comment on column public.privacy_notice_acknowledgements.acknowledged_at is
    'Data e hora da ciencia, geradas pelo banco de dados.';

-- 2. Acesso restrito: cada usuario autenticado pode consultar somente o proprio registro.
alter table public.privacy_notice_acknowledgements enable row level security;

revoke all on table public.privacy_notice_acknowledgements from anon, authenticated;
grant select on table public.privacy_notice_acknowledgements to authenticated;

drop policy if exists privacy_notice_acknowledgements_select_own
    on public.privacy_notice_acknowledgements;
create policy privacy_notice_acknowledgements_select_own
    on public.privacy_notice_acknowledgements
    for select
    to authenticated
    using ((select auth.uid()) = user_id);

-- 3. O servico de autenticacao envia privacy_notice_version somente depois
-- que a pessoa marca a caixa obrigatoria do formulario. A ausencia da versao
-- faz o cadastro falhar, inclusive se a requisicao for feita fora da interface.
create or replace function public.record_privacy_notice_acknowledgement()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
    notice_version_value text;
begin
    notice_version_value := nullif(
        btrim(coalesce(new.raw_user_meta_data, '{}'::jsonb) ->> 'privacy_notice_version'),
        ''
    );

    if notice_version_value is null then
        raise exception 'Cadastro recusado: a versao do Aviso de Privacidade nao foi informada.';
    end if;

    insert into public.privacy_notice_acknowledgements (
        user_id,
        notice_version
    )
    values (
        new.id,
        notice_version_value
    )
    on conflict (user_id, notice_version) do nothing;

    return new;
end;
$$;

revoke all on function public.record_privacy_notice_acknowledgement()
    from public, anon, authenticated;

-- 4. Gatilho independente do gatilho existente que cria profiles.
drop trigger if exists on_auth_user_privacy_notice_acknowledgement
    on auth.users;
create trigger on_auth_user_privacy_notice_acknowledgement
after insert on auth.users
for each row
execute function public.record_privacy_notice_acknowledgement();

commit;