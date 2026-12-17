# Etapa 3.5 — Integração da base de conhecimento ao chat

## O que foi implementado

1. O usuário autenticado envia uma pergunta pelo chat Streamlit.
2. O repositório consulta somente artigos ativos no Supabase, com a sessão da pessoa e as políticas RLS já configuradas.
3. O serviço TF-IDF decide se há correspondência segura, ambiguidade ou ausência de resultado.
4. Quando existe um artigo adequado, `google-genai` envia a pergunta e o conteúdo aprovado ao Gemini 3.5 Flash-Lite.
5. A interface mostra a resposta e a fonte consultada.
6. Se não houver correspondência, a aplicação informa a necessidade de atendimento humano sem inventar uma resposta.
7. Se o Gemini falhar, o chat exibe o texto original do artigo e identifica explicitamente a contingência.

## Configuração local

No arquivo `.streamlit/secrets.toml`, mantenha as credenciais Supabase já utilizadas e acrescente:

```toml
GEMINI_API_KEY = "SUA_CHAVE_GEMINI"
GEMINI_MODEL = "gemini-3.5-flash-lite"
```

Obtenha a chave no Google AI Studio. Não a coloque no código, no Git ou em mensagens. O arquivo real `secrets.toml` já é ignorado pelo `.gitignore`; não o substitua pelo arquivo de exemplo.

Instale a nova dependência com o ambiente virtual do projeto:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Testes locais

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Os testes automatizados simulam o cliente Gemini e não fazem chamadas externas.

## Testes funcionais na aplicação

Na raiz do projeto, execute:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Entre com uma conta já confirmada e execute os cenários abaixo:

| Pergunta | Comportamento esperado |
|---|---|
| Como faço para solicitar minhas férias? | Artigo de RH localizado, resposta Gemini e fonte identificada. |
| Esqueci minha senha de acesso à empresa. Como recupero? | Artigo `TI001` localizado, resposta Gemini e fonte identificada. |
| Como faço a prestação de contas de uma viagem? | Artigo Financeiro localizado, resposta Gemini e fonte identificada. |
| Qual é a política de licença para estudos no exterior? | Sem resposta inventada; informar necessidade de atendimento humano. |

Para validar a contingência, interrompa temporariamente o acesso à chave Gemini (por exemplo, remova-a apenas do `secrets.toml` e reinicie a aplicação). Uma pergunta conhecida deve exibir o texto original do procedimento com aviso de contingência. Depois, restaure a configuração. Não compartilhe a chave ou capturas que a revelem.

## Limitações desta etapa

- O histórico é mantido apenas em memória na sessão do navegador; não é salvo permanentemente.
- Perguntas sem correspondência não geram ticket automaticamente; o chat informa que é necessário atendimento humano.
- A busca TF-IDF é lexical e pode não reconhecer todos os sinônimos; a pontuação não representa uma probabilidade.
- Os testes reais com Gemini dependem de uma chave válida, disponibilidade e cotas do projeto Google AI Studio.


## Referências técnicas

- Google AI for Developers — Gemini API, início rápido: https://ai.google.dev/gemini-api/docs/get-started
- Google AI for Developers — modelos disponíveis: https://ai.google.dev/gemini-api/docs/models
- Google Gen AI Python SDK: https://pypi.org/project/google-genai/
