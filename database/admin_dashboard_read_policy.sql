-- Leitura dos indicadores administrativos
-- Funcionários continuam vendo somente os próprios registros.
-- A Equipe de Suporte continua vendo apenas solicitações enviadas ao suporte.
-- Administradores passam a consultar todos os registros para calcular indicadores completos.

alter table public.service_requests enable row level security;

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
          and p.role = 'admin'
    )
    or (
        status in ('encaminhar', 'em_atendimento', 'aguardando_usuario', 'encerrado')
        and exists (
            select 1
            from public.profiles as p
            where p.id = (select auth.uid())
              and p.role = 'attendant'
        )
    )
);