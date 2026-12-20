-- ConectaDesk IA | Etapa 3.8 - Escolha do funcionário antes do encaminhamento
-- Execute uma única vez no SQL Editor do Supabase, após a migração da Etapa 3.7.
-- Mantém todos os protocolos e registros anteriores.

-- 1. Novos estados para controlar a decisão do funcionário.
alter table public.service_requests
    drop constraint if exists service_requests_status_check;

alter table public.service_requests
    add constraint service_requests_status_check check (status in (
        'respondido', 'fallback_base', 'encaminhar', 'esclarecer',
        'erro_base', 'erro_api', 'incompleto', 'entrada_invalida',
        'em_atendimento', 'aguardando_usuario', 'encerrado',
        'aguardando_confirmacao', 'nao_encaminhado'
    ));

-- 2. Reforça a política de leitura: a Equipe de Suporte só vê registros
-- que o funcionário efetivamente enviou para atendimento humano.
drop policy if exists service_requests_select_owner_or_support
    on public.service_requests;
create policy service_requests_select_owner_or_support
on public.service_requests
for select
to authenticated
using (
    user_id = (select auth.uid())
    or (
        status in ('encaminhar', 'em_atendimento', 'aguardando_usuario', 'encerrado')
        and exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.role in ('attendant', 'admin')
        )
    )
);

-- 3. Impede que o cliente crie diretamente um chamado já encaminhado.
-- O funcionário pode registrar a pergunta em estado privado, e somente
-- a função decide_service_request_support pode torná-la visível à equipe.
drop policy if exists service_requests_insert_owner
    on public.service_requests;
create policy service_requests_insert_owner
on public.service_requests
for insert
to authenticated
with check (
    user_id = (select auth.uid())
    and status in (
        'respondido', 'fallback_base', 'esclarecer', 'erro_base',
        'erro_api', 'incompleto', 'entrada_invalida', 'aguardando_confirmacao'
    )
);

-- 4. Decisão segura e atômica. Somente o proprietário do registro pode
-- confirmar o encaminhamento ou optar por não enviá-lo ao suporte.
create or replace function public.decide_service_request_support(
    p_request_id uuid,
    p_send_to_support boolean
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
    v_request public.service_requests%rowtype;
    v_next_status text;
begin
    if auth.uid() is null then
        raise exception 'Autenticação necessária.';
    end if;
    if p_send_to_support is null then
        raise exception 'Informe se deseja enviar a solicitação ao suporte.';
    end if;

    select * into v_request
    from public.service_requests as sr
    where sr.id = p_request_id
    for update;

    if not found then
        raise exception 'Solicitação não encontrada.';
    end if;
    if v_request.user_id is distinct from auth.uid() then
        raise exception 'Você não pode decidir sobre uma solicitação de outra pessoa.';
    end if;
    if v_request.status <> 'aguardando_confirmacao' then
        raise exception 'Esta solicitação já recebeu uma decisão ou não aguarda confirmação.';
    end if;

    v_next_status := case
        when p_send_to_support then 'encaminhar'
        else 'nao_encaminhado'
    end;

    update public.service_requests
    set status = v_next_status
    where id = p_request_id;

    select * into v_request
    from public.service_requests as sr
    where sr.id = p_request_id;

    return to_jsonb(v_request);
end;
$$;

revoke all on function public.decide_service_request_support(uuid, boolean) from public, anon;
grant execute on function public.decide_service_request_support(uuid, boolean) to authenticated;

-- 5. Verificações pós-migração (execute separadamente).
-- select status, count(*) from public.service_requests group by status order by status;
-- select policyname, cmd from pg_policies
-- where schemaname = 'public' and tablename = 'service_requests'
-- order by policyname;
-- select routine_name from information_schema.routines
-- where routine_schema = 'public'
--   and routine_name = 'decide_service_request_support';
