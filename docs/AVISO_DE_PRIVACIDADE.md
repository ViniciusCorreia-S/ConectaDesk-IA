# Aviso de Privacidade — ConectaDesk IA

**Versão:** 1.0  
**Finalidade deste documento:** informar, em linguagem simples, como o protótipo ConectaDesk IA trata dados pessoais.

> **Importante:** o ConectaTech é uma organização fictícia criada para fins acadêmicos. Este aviso é uma versão demonstrativa para o projeto. Antes de utilizar a aplicação em uma organização real, o controlador deverá completar e validar as informações institucionais, bases legais, prazos de retenção, transferências internacionais e canal de contato com apoio jurídico ou de privacidade.

## 1. Quem é responsável pelo tratamento

No cenário demonstrativo, a organização responsável é a **ConectaTech**, representada pelo projeto ConectaDesk IA. Como a ConectaTech é fictícia, este projeto ainda não possui razão social, endereço, encarregado de dados ou canal institucional real definido.

Em uma implantação real, esses dados deverão ser substituídos pela identificação e pelos contatos do controlador e, quando aplicável, do encarregado pelo tratamento de dados pessoais.

## 2. Quais dados podem ser tratados

De acordo com as funcionalidades utilizadas, o ConectaDesk IA pode tratar:

- **Dados da conta:** nome, endereço de e-mail, identificador da conta e informações técnicas de autenticação gerenciadas pelo Supabase Auth. A aplicação não armazena a senha em uma tabela própria.
- **Dados de atendimento:** perguntas enviadas no Chat, respostas apresentadas, artigos de conhecimento relacionados, código do atendimento, situação, departamento, datas e horários.
- **Mensagens de suporte:** mensagens trocadas entre o funcionário e a Equipe de Suporte, além do resumo da conversa quando gerado.
- **Avaliações:** nota de satisfação e comentário opcional enviado pelo usuário.
- **Registros administrativos:** informações necessárias para acompanhar solicitações e dúvidas sem resposta, observadas as permissões de cada perfil.
- **Registro de ciência deste aviso:** identificador da conta, versão do aviso apresentada e data/hora registrada pelo banco de dados.

Não informe dados pessoais sensíveis, senhas, documentos, dados financeiros, informações confidenciais ou dados de terceiros nas perguntas enviadas à IA.

## 3. Para quais finalidades os dados são utilizados

Os dados são utilizados, conforme a funcionalidade acionada, para:

- criar, autenticar e proteger contas;
- apresentar orientações internas e respostas assistidas por inteligência artificial;
- registrar e permitir a consulta do histórico de atendimentos;
- encaminhar dúvidas à Equipe de Suporte e manter a conversa vinculada ao atendimento;
- receber avaliações e acompanhar a qualidade do serviço;
- identificar dúvidas que ainda não estão cobertas pela Base de conhecimento;
- administrar acessos e produzir métricas operacionais.

O controlador deverá definir e documentar a hipótese legal adequada para cada finalidade. A marcação da ciência deste aviso comprova a apresentação da informação e a manifestação registrada pelo usuário; **não representa consentimento genérico nem substitui a definição da base legal aplicável**.

## 4. Uso de inteligência artificial

O ConectaDesk IA utiliza a API do **Google Gemini** para apoiar a elaboração de respostas e resumos. Para gerar uma resposta, a aplicação pode encaminhar ao serviço a pergunta digitada e o conteúdo do artigo interno recuperado como referência.

As perguntas e respostas também podem ser registradas no histórico do ConectaDesk IA. O tratamento realizado pelo provedor de IA depende dos termos, configurações, modalidade e políticas aplicáveis à conta que utiliza a API.

Por segurança, durante a avaliação deste protótipo, não envie informações pessoais, sensíveis, sigilosas ou confidenciais ao Chat. Em uma utilização real, a organização deverá avaliar formalmente o tratamento realizado pelo provedor, as configurações da conta e as medidas de minimização ou proteção de dados antes de habilitar o envio de informações pessoais.

## 5. Serviços utilizados e compartilhamento

A aplicação utiliza serviços de terceiros para operar:

- **Supabase:** autenticação e armazenamento de perfis, solicitações, mensagens, avaliações e registros relacionados ao funcionamento do sistema.
- **Streamlit Community Cloud:** hospedagem e disponibilização da aplicação web.
- **Google Gemini API:** processamento de perguntas e geração de respostas ou resumos quando a integração está habilitada.

Esses fornecedores recebem ou processam dados na medida necessária para fornecer seus serviços, conforme a arquitetura e as configurações do projeto. O controlador deverá verificar os contratos, as políticas aplicáveis, os locais de processamento, as medidas de segurança e eventuais transferências internacionais antes de uma implantação real.

Os dados não devem ser comercializados. O acesso interno deve respeitar os perfis e as permissões da aplicação.

## 6. Armazenamento e prazo de retenção

Os dados de conta são administrados pelo Supabase Auth. Os registros de atendimento, mensagens e avaliações são armazenados no banco de dados do projeto. A aplicação mantém histórico para permitir o acompanhamento das solicitações.

**Este protótipo ainda não possui uma política automática de retenção e descarte com prazos definidos.** Em uma implantação real, o controlador deverá estabelecer prazos conforme cada finalidade, obrigações aplicáveis e necessidade de conservação, além de implementar procedimentos de revisão, anonimização ou eliminação quando cabíveis.

## 7. Segurança e controle de acesso

O projeto utiliza autenticação, separação de perfis (`user`, `attendant` e `admin`) e políticas de segurança em nível de linha (RLS) no Supabase para limitar o acesso aos registros. Senhas não são gravadas em tabelas próprias da aplicação, e as chaves de integração devem permanecer em configurações protegidas, nunca no repositório público.

Nenhuma medida tecnológica elimina todos os riscos. A organização responsável deverá manter controles de acesso, gestão de credenciais, atualizações, cópias de segurança, monitoramento e procedimentos de resposta a incidentes compatíveis com o uso real.

## 8. Direitos do titular

Nos termos da Lei Geral de Proteção de Dados Pessoais (Lei nº 13.709/2018), o titular pode solicitar, conforme aplicável e observadas as condições legais:

- confirmação da existência de tratamento e acesso aos dados;
- correção de dados incompletos, inexatos ou desatualizados;
- informação sobre o uso e o compartilhamento de dados;
- anonimização, bloqueio ou eliminação de dados desnecessários, excessivos ou tratados em desconformidade;
- portabilidade, quando aplicável;
- eliminação de dados tratados com consentimento, ressalvadas as hipóteses legais de conservação;
- revisão de decisões tomadas unicamente com base em tratamento automatizado, quando aplicável;
- demais direitos previstos na legislação.

O atendimento de uma solicitação depende da verificação de identidade, da análise do pedido e das hipóteses legais de conservação. O protótipo ainda não oferece uma central automatizada para exercer esses direitos.

## 9. Como entrar em contato

O canal institucional para solicitações de privacidade **ainda não foi definido**, pois a ConectaTech é fictícia neste projeto. Antes de uma utilização real, esta seção deverá apresentar um endereço de contato válido do controlador ou do encarregado, quando aplicável.

## 10. Ciência do aviso

Durante o cadastro, o usuário deve abrir e consultar este aviso e marcar a opção **“Li e estou ciente do Aviso de Privacidade do ConectaDesk IA.”** para prosseguir.

O sistema registra o identificador da conta, a versão do aviso e a data/hora da manifestação. A versão atual é **1.0**. A ciência é registrada para fins de transparência e rastreabilidade e não deve ser interpretada como autorização genérica para qualquer tratamento de dados.

## 11. Atualizações deste aviso

O documento poderá ser atualizado quando houver mudança nas funcionalidades, nos dados tratados, nas finalidades ou nos fornecedores. Cada versão deve possuir identificação própria e ser apresentada aos usuários conforme a regra de atualização definida pelo controlador.

---

**Referência legal:** Brasil, Lei nº 13.709, de 14 de agosto de 2018 (Lei Geral de Proteção de Dados Pessoais — LGPD). Este texto é informativo e demonstrativo, não constitui parecer jurídico.
