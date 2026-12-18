-- ConectaDesk IA | Fila humana, mensagens, atribuição e resumo de IA
-- Execute no SQL Editor após service_requests_schema.sql.
-- O script preserva os protocolos e atendimentos já existentes.

-- 1. Metadados de atribuição, solicitante e resumo.
alter table public.service_requests
    add column if not exists solicitante_nome text,
    add column if not exists assigned_to uuid references auth.users(id) on delete set null,
    add column if not exists assigned_at timestamptz,
    add column if not exists resumo_atendimento text,
    add column if not exists closed_at timestamptz,
    add column if not exists closed_by uuid references auth.users(id) on delete set null;

-- Preenche o nome dos atendimentos já registrados sem expor e-mails.
update public.service_requests as sr
set solicitante_nome = p.full_name
from public.profiles as p
where p.id = sr.user_id
  and sr.solicitante_nome is null;

-- Nome do solicitante é obtido do perfil autenticado, nunca de um campo livre enviado pelo navegador.
create or replace function public.set_service_request_requester_name()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
    select p.full_name
      into new.solicitante_nome
      from public.profiles as p
     where p.id = new.user_id;
    return new;
end;
$$;

drop trigger if exists service_requests_set_requester_name on public.service_requests;
create trigger service_requests_set_requester_name
before insert on public.service_requests
for each row execute function public.set_service_request_requester_name();

-- 2. Novos estados para a conversa com a equipe humana.
alter table public.service_requests
    drop constraint if exists service_requests_status_check;
alter table public.service_requests
    add constraint service_requests_status_check check (status in (
        'respondido', 'fallback_base', 'encaminhar', 'esclarecer',
        'erro_base', 'erro_api', 'incompleto', 'entrada_invalida',
        'em_atendimento', 'aguardando_usuario', 'encerrado'
    ));

create index if not exists idx_service_requests_support_queue
    on public.service_requests (status, created_at asc)
    where status in ('encaminhar', 'em_atendimento', 'aguardando_usuario');
create index if not exists idx_service_requests_assigned_to
    on public.service_requests (assigned_to, status, created_at desc);

-- 3. Mensagens da conversa associadas ao protocolo.
create table if not exists public.service_request_messages (
    id uuid primary key default gen_random_uuid(),
    request_id uuid not null references public.service_requests(id) on delete cascade,
    sender_id uuid not null references auth.users(id) on delete cascade,
    sender_role text not null check (sender_role in ('user', 'attendant', 'admin')),
    message text not null check (length(btrim(message)) between 1 and 4000),
    created_at timestamptz not null default now()
);

create index if not exists idx_service_request_messages_request_created
    on public.service_request_messages (request_id, created_at asc);

alter table public.service_request_messages enable row level security;
revoke all on table public.service_request_messages from anon, authenticated;
grant select on table public.service_request_messages to authenticated;

drop policy if exists service_request_messages_select_visible_request
    on public.service_request_messages;
create policy service_request_messages_select_visible_request
on public.service_request_messages
for select
to authenticated
using (
    exists (
        select 1
        from public.service_requests as sr
        where sr.id = service_request_messages.request_id
          and (
              sr.user_id = (select auth.uid())
              or exists (
                  select 1
                  from public.profiles as p
                  where p.id = (select auth.uid())
                    and p.role in ('attendant', 'admin')
              )
          )
    )
);

-- 4. Atendente/admin assume um atendimento pendente. O bloqueio FOR UPDATE
-- impede dois atendentes de assumirem o mesmo chamado ao mesmo tempo.
create or replace function public.claim_service_request(p_request_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_role text;
    v_request public.service_requests%rowtype;
begin
    if auth.uid() is null then
        raise exception 'Autenticação necessária.';
    end if;

    select p.role into v_role
    from public.profiles as p
    where p.id = auth.uid();

    if coalesce(v_role, '') not in ('attendant', 'admin') then
        raise exception 'Somente atendentes ou administradores podem assumir chamados.';
    end if;

    select * into v_request
    from public.service_requests as sr
    where sr.id = p_request_id
    for update;

    if not found then
        raise exception 'Atendimento não encontrado.';
    end if;
    if v_request.status <> 'encaminhar' or v_request.assigned_to is not null then
        raise exception 'Este atendimento não está mais disponível para assumir.';
    end if;

    update public.service_requests
    set assigned_to = auth.uid(),
        assigned_at = now(),
        status = 'em_atendimento'
    where id = p_request_id;

    select * into v_request
    from public.service_requests as sr
    where sr.id = p_request_id;

    return to_jsonb(v_request);
end;
$$;

-- 5. Funcionário pode complementar um chamado próprio aberto; atendente só
-- responde ao chamado que assumiu; admin pode intervir em qualquer chamado aberto.
create or replace function public.post_service_request_message(
    p_request_id uuid,
    p_message text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_role text;
    v_request public.service_requests%rowtype;
    v_message public.service_request_messages%rowtype;
    v_next_status text;
begin
    if auth.uid() is null then
        raise exception 'Autenticação necessária.';
    end if;
    if p_message is null or length(btrim(p_message)) not between 1 and 4000 then
        raise exception 'A mensagem deve possuir entre 1 e 4.000 caracteres.';
    end if;

    select p.role into v_role
    from public.profiles as p
    where p.id = auth.uid();

    select * into v_request
    from public.service_requests as sr
    where sr.id = p_request_id
    for update;

    if not found then
        raise exception 'Atendimento não encontrado.';
    end if;
    if v_request.status = 'encerrado' then
        raise exception 'Este atendimento já foi encerrado.';
    end if;

    if v_role = 'user' then
        if v_request.user_id <> auth.uid() then
            raise exception 'Você não pode responder a um atendimento de outra pessoa.';
        end if;
        if v_request.status not in ('encaminhar', 'em_atendimento', 'aguardando_usuario') then
            raise exception 'Este atendimento não aceita novas mensagens.';
        end if;
        v_next_status := case
            when v_request.assigned_to is null then 'encaminhar'
            else 'em_atendimento'
        end;
    elsif v_role = 'attendant' then
        if v_request.assigned_to is distinct from auth.uid() then
            raise exception 'Assuma este atendimento antes de responder.';
        end if;
        if v_request.status not in ('em_atendimento', 'aguardando_usuario') then
            raise exception 'Este atendimento não está disponível para resposta.';
        end if;
        v_next_status := 'aguardando_usuario';
    elsif v_role = 'admin' then
        if v_request.status not in ('encaminhar', 'em_atendimento', 'aguardando_usuario') then
            raise exception 'Este atendimento não está disponível para resposta.';
        end if;
        v_next_status := 'aguardando_usuario';
    else
        raise exception 'Perfil sem permissão para enviar mensagens.';
    end if;

    insert into public.service_request_messages (
        request_id, sender_id, sender_role, message
    ) values (
        p_request_id, auth.uid(), v_role, btrim(p_message)
    ) returning * into v_message;

    update public.service_requests
    set status = v_next_status
    where id = p_request_id;

    return to_jsonb(v_message);
end;
$$;

-- 6. Salvar resumo da conversa gerado pela IA, apenas para o atendente responsável ou admin.
create or replace function public.save_service_request_summary(
    p_request_id uuid,
    p_summary text
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_role text;
    v_request public.service_requests%rowtype;
begin
    if auth.uid() is null then
        raise exception 'Autenticação necessária.';
    end if;
    if p_summary is null or length(btrim(p_summary)) not between 15 and 1200 then
        raise exception 'Resumo inválido.';
    end if;

    select p.role into v_role
    from public.profiles as p
    where p.id = auth.uid();

    select * into v_request
    from public.service_requests as sr
    where sr.id = p_request_id
    for update;

    if not found then
        raise exception 'Atendimento não encontrado.';
    end if;
    if coalesce(v_role, '') not in ('attendant', 'admin') then
        raise exception 'Perfil sem permissão para salvar resumo.';
    end if;
    if v_role = 'attendant' and v_request.assigned_to is distinct from auth.uid() then
        raise exception 'Somente o atendente responsável pode salvar o resumo.';
    end if;

    update public.service_requests
    set resumo_atendimento = btrim(p_summary)
    where id = p_request_id;

    select * into v_request
    from public.service_requests as sr
    where sr.id = p_request_id;
    return to_jsonb(v_request);
end;
$$;

-- 7. Encerramento autorizado do atendimento.
create or replace function public.close_service_request(p_request_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_role text;
    v_request public.service_requests%rowtype;
begin
    if auth.uid() is null then
        raise exception 'Autenticação necessária.';
    end if;

    select p.role into v_role
    from public.profiles as p
    where p.id = auth.uid();

    select * into v_request
    from public.service_requests as sr
    where sr.id = p_request_id
    for update;

    if not found then
        raise exception 'Atendimento não encontrado.';
    end if;
    if coalesce(v_role, '') not in ('attendant', 'admin') then
        raise exception 'Perfil sem permissão para encerrar atendimento.';
    end if;
    if v_role = 'attendant' and v_request.assigned_to is distinct from auth.uid() then
        raise exception 'Somente o atendente responsável pode encerrar o atendimento.';
    end if;
    if v_request.status = 'encerrado' then
        raise exception 'Este atendimento já está encerrado.';
    end if;

    update public.service_requests
    set status = 'encerrado', closed_at = now(), closed_by = auth.uid()
    where id = p_request_id;

    select * into v_request
    from public.service_requests as sr
    where sr.id = p_request_id;
    return to_jsonb(v_request);
end;
$$;

-- 8. Somente estas funções podem modificar atribuição, mensagens, resumo e status.
revoke all on function public.claim_service_request(uuid) from public, anon;
revoke all on function public.post_service_request_message(uuid, text) from public, anon;
revoke all on function public.save_service_request_summary(uuid, text) from public, anon;
revoke all on function public.close_service_request(uuid) from public, anon;
grant execute on function public.claim_service_request(uuid) to authenticated;
grant execute on function public.post_service_request_message(uuid, text) to authenticated;
grant execute on function public.save_service_request_summary(uuid, text) to authenticated;
grant execute on function public.close_service_request(uuid) to authenticated;

-- Não há política/grant de UPDATE/DELETE direto para usuários autenticados.
-- A equipe altera o estado apenas pelas funções acima, que verificam o perfil e a atribuição.
