-- Gestão administrativa de artigos
-- O cadastro utiliza função transacional para gerar IDs sequenciais por departamento.
-- A exclusão não é oferecida pela aplicação: os artigos devem ser desativados
-- para preservar histórico e referências dos atendimentos.

revoke delete on table public.knowledge_articles from authenticated;
drop policy if exists knowledge_articles_delete_admin on public.knowledge_articles;

create or replace function public.create_knowledge_article(
    p_departamento text,
    p_assunto text,
    p_palavras_chave text,
    p_pergunta_exemplo text,
    p_resposta text,
    p_fonte text,
    p_ativo boolean default true
)
returns public.knowledge_articles
language plpgsql
set search_path = ''
as $$
declare
    v_role text;
    v_prefix text;
    v_next integer;
    v_id text;
    v_article public.knowledge_articles;
begin
    select p.role
      into v_role
      from public.profiles as p
     where p.id = (select auth.uid());

    if coalesce(v_role, '') <> 'admin' then
        raise exception 'Apenas administradores podem cadastrar artigos.'
            using errcode = '42501';
    end if;

    if p_departamento not in (
        'Recursos Humanos',
        'Tecnologia da Informação',
        'Financeiro',
        'Administrativo'
    ) then
        raise exception 'Departamento inválido.' using errcode = '22023';
    end if;

    if nullif(btrim(p_assunto), '') is null
       or nullif(btrim(p_palavras_chave), '') is null
       or nullif(btrim(p_pergunta_exemplo), '') is null
       or nullif(btrim(p_resposta), '') is null
       or nullif(btrim(p_fonte), '') is null then
        raise exception 'Todos os campos textuais são obrigatórios.' using errcode = '22023';
    end if;

    if char_length(btrim(p_assunto)) > 160
       or char_length(btrim(p_palavras_chave)) > 500
       or char_length(btrim(p_pergunta_exemplo)) > 500
       or char_length(btrim(p_resposta)) > 10000
       or char_length(btrim(p_fonte)) > 250 then
        raise exception 'Um ou mais campos excedem o tamanho permitido.' using errcode = '22023';
    end if;

    v_prefix := case p_departamento
        when 'Recursos Humanos' then 'RH'
        when 'Tecnologia da Informação' then 'TI'
        when 'Financeiro' then 'FIN'
        when 'Administrativo' then 'ADM'
    end;

    -- Serializa cadastros simultâneos do mesmo departamento.
    perform pg_advisory_xact_lock(
        hashtext('conectadesk:knowledge_articles'),
        hashtext(v_prefix)
    );

    select coalesce(max(substring(a.id from char_length(v_prefix) + 1)::integer), 0) + 1
      into v_next
      from public.knowledge_articles as a
     where a.id ~ ('^' || v_prefix || '[0-9]+$');

    v_id := v_prefix || lpad(v_next::text, 3, '0');

    insert into public.knowledge_articles (
        id, departamento, assunto, palavras_chave,
        pergunta_exemplo, resposta, fonte, ativo
    ) values (
        v_id, p_departamento, btrim(p_assunto), btrim(p_palavras_chave),
        btrim(p_pergunta_exemplo), btrim(p_resposta), btrim(p_fonte), coalesce(p_ativo, true)
    )
    returning * into v_article;

    return v_article;
end;
$$;

revoke all on function public.create_knowledge_article(
    text, text, text, text, text, text, boolean
) from public, anon;
grant execute on function public.create_knowledge_article(
    text, text, text, text, text, text, boolean
) to authenticated;

comment on function public.create_knowledge_article(
    text, text, text, text, text, text, boolean
) is 'Cadastra artigo para administradores com identificador sequencial por departamento.';