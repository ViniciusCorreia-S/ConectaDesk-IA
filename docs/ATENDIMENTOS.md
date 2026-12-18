# Etapa 3.6 — Protocolos e histórico de atendimentos

## Objetivo

Registrar no Supabase cada pergunta enviada pelo chat, com sua resposta, status, referência documental e protocolo gerado pelo banco. Permitir que a pessoa autenticada consulte seu próprio histórico mesmo depois de encerrar a sessão.

## Arquivos envolvidos

- `database/service_requests_schema.sql`: tabela, sequência de protocolos, índices e políticas RLS.
- `repositories/service_request_repository.py`: inserção e consulta de atendimentos.
- `app.py`: navegação entre Atendimento e Meus atendimentos, exibição do protocolo.
- `services/chat_service.py`: mensagem de encaminhamento atualizada para informar que será criado um protocolo.
- `tests/test_service_request_repository.py`: testes unitários do repositório.

## Etapa A — Criar a estrutura no Supabase

1. Abra o projeto Supabase.
2. Acesse **SQL Editor**.
3. Abra o arquivo `database/service_requests_schema.sql` no VS Code.
4. Copie todo o conteúdo e cole no SQL Editor.
5. Execute uma única vez.

O script deve ser executado depois de `database/schema.sql` e `database/knowledge_schema.sql`. Ele não apaga nem altera registros existentes.

## Etapa B — Verificar a estrutura

Execute no SQL Editor:

```sql
select to_regclass('public.service_requests') as tabela_criada;

select policyname, cmd
from pg_policies
where schemaname = 'public'
  and tablename = 'service_requests'
order by policyname;

select
    has_table_privilege('authenticated', 'public.service_requests', 'SELECT') as pode_consultar,
    has_table_privilege('authenticated', 'public.service_requests', 'INSERT') as pode_inserir,
    has_table_privilege('authenticated', 'public.service_requests', 'UPDATE') as pode_atualizar,
    has_table_privilege('authenticated', 'public.service_requests', 'DELETE') as pode_excluir;
```

Resultado esperado:

- `tabela_criada`: `service_requests`.
- Duas políticas: `service_requests_select_owner_or_support` e `service_requests_insert_owner`.
- `pode_consultar = true`.
- `pode_inserir = true`.
- `pode_atualizar = false`.
- `pode_excluir = false`.

A política de consulta permite que cada funcionário veja apenas seus próprios registros. `attendant` e `admin` podem consultar todos os registros para a fila que será criada em etapa posterior. A política de inserção exige que `user_id` seja igual à identidade autenticada (`auth.uid()`).

## Etapa C — Atualizar e testar localmente

Na raiz do projeto, execute:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

A suíte atual deve terminar com `Ran 62 tests` e `OK`.

Inicie a aplicação:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Entre com uma conta de papel `user`, abra **Atendimento** e envie uma pergunta conhecida, por exemplo:

`Como faço para solicitar minhas férias?`

A resposta deve exibir um protocolo semelhante a `CD-20261217-000001`. O valor real é criado no PostgreSQL e será diferente do exemplo.

## Etapa D — Validar o histórico

1. Clique em **Meus atendimentos**.
2. Confirme que o protocolo aparece com pergunta, resposta, status, departamento e fonte.
3. Saia da conta e entre novamente com o mesmo usuário.
4. Abra **Meus atendimentos** novamente e confirme que o mesmo registro continua presente.
5. No SQL Editor, execute:

```sql
select protocolo, user_id, pergunta, resposta, status,
       departamento, artigo_id, fonte, created_at
from public.service_requests
order by created_at desc
limit 20;
```

O registro recém-criado deve aparecer na primeira linha.

## Estados de atendimento registrados

A tabela aceita os estados `respondido`, `fallback_base`, `encaminhar`, `esclarecer`, `erro_base`, `erro_api`, `incompleto` e `entrada_invalida`.

## Limites desta etapa

- O funcionário consulta apenas os próprios atendimentos.
- O registro é imutável pela aplicação nesta etapa: não existem privilégios de `UPDATE` ou `DELETE` para `authenticated`.
- Atendentes e administradores já podem consultar todos os registros via RLS, mas a tela de fila ainda será feita depois.
- Não há atribuição de atendente, resposta humana, alteração de status ou notificações nesta etapa.
- Se a gravação falhar, a aplicação ainda mostra a resposta disponível e avisa que não conseguiu salvar o protocolo.
