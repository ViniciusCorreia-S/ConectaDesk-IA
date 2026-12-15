-- ConectaDesk IA | Estrutura inicial de perfis e controle de acesso
-- Execute no SQL Editor do seu projeto Supabase.
-- Contas novas sempre recebem role='user'. Atendente/admin são atribuídos
-- manualmente por um administrador do projeto, nunca pelo formulário público.

create table if not exists public.profiles (
    id uuid primary key references auth.users(id) on delete cascade,
    full_name text not null,
    role text not null default 'user'
        check (role in ('user', 'attendant', 'admin')),
    created_at timestamptz not null default now()
);

alter table public.profiles enable row level security;

-- Remove permissões genéricas e concede apenas leitura do próprio perfil.
revoke all on table public.profiles from anon, authenticated;
grant select (id, full_name, role, created_at) on table public.profiles to authenticated;

 drop policy if exists "profiles_select_own" on public.profiles;
create policy "profiles_select_own"
    on public.profiles
    for select
    to authenticated
    using (auth.uid() = id);

-- Cria um perfil básico quando a conta é criada no Supabase Auth.
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    insert into public.profiles (id, full_name, role)
    values (
        new.id,
        coalesce(
            nullif(trim(new.raw_user_meta_data ->> 'full_name'), ''),
            split_part(coalesce(new.email, 'usuario'), '@', 1)
        ),
        'user'
    )
    on conflict (id) do nothing;
    return new;
end;
$$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
    after insert on auth.users
    for each row execute function public.handle_new_user();

-- Exemplo: após criar sua própria conta, atribua o perfil administrador
-- substituindo o e-mail pelo endereço usado no cadastro.
-- Execute manualmente no SQL Editor com a conta proprietária do projeto:
-- update public.profiles
-- set role = 'admin'
-- where id = (select id from auth.users where email = 'seu-email@exemplo.com');
