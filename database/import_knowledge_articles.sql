-- ConectaDesk IA | Importação inicial da base de conhecimento
-- Fonte: base_conhecimento_conectadesk.csv (Sprint 07)
-- Contém os 12 procedimentos originais da ConectaTech fictícia.
--
-- Pré-requisito: executar database/knowledge_schema.sql antes deste arquivo.
-- Segurança: execute no SQL Editor do projeto Supabase.
-- Idempotência: artigos com ID já existente NÃO serão sobrescritos.
-- Os artigos importados recebem ativo = TRUE pelo valor padrão da tabela.

BEGIN;

INSERT INTO public.knowledge_articles (
    id, departamento, assunto, palavras_chave, pergunta_exemplo, resposta, fonte
)
VALUES
    ('RH001', 'Recursos Humanos', 'Solicitação de férias', 'férias;descanso;período de férias;agendar férias', 'Como solicito minhas férias?', 'Na ConectaTech, o funcionário deve registrar a solicitação de férias no portal interno e informar o período desejado. O gestor avalia a solicitação conforme o planejamento da equipe. Após a aprovação do gestor, o RH confirma o registro. Este procedimento é uma regra fictícia criada para o protótipo.', 'Manual fictício de Recursos Humanos'),
    ('RH002', 'Recursos Humanos', 'Consulta de benefícios', 'benefícios;vale alimentação;vale transporte;plano de saúde', 'Onde consulto os benefícios oferecidos?', 'Na ConectaTech, as informações sobre benefícios ficam disponíveis no portal interno, na seção Recursos Humanos > Benefícios. Em caso de divergência ou dúvida sobre a elegibilidade, o funcionário deve abrir uma solicitação para o RH. O protótipo não presume valores ou condições específicas de benefícios.', 'Manual fictício de Recursos Humanos'),
    ('RH003', 'Recursos Humanos', 'Faltas e justificativas', 'falta;ausência;atestado;justificativa;afastamento', 'Como envio uma justificativa de ausência?', 'Na ConectaTech, o funcionário deve comunicar a ausência ao gestor e registrar a justificativa no portal interno, na seção Recursos Humanos > Ausências. Quando houver documento comprobatório, ele deve ser anexado no canal indicado pelo RH. Dúvidas sobre prazos ou situações especiais devem ser encaminhadas ao RH.', 'Manual fictício de Recursos Humanos'),
    ('TI001', 'Tecnologia da Informação', 'Recuperação de senha', 'senha;esqueci senha;redefinir senha;acesso bloqueado;login', 'Como recupero minha senha corporativa?', 'Na ConectaTech, o funcionário deve utilizar a opção ''Esqueci minha senha'' na tela de acesso e seguir as instruções de verificação. Se não conseguir concluir a redefinição ou se a conta estiver bloqueada, deve abrir um chamado para o suporte de TI. Nunca compartilhe sua senha com outra pessoa.', 'Manual fictício de Tecnologia da Informação'),
    ('TI002', 'Tecnologia da Informação', 'Acesso a sistemas', 'acesso;sistema;permissão;usuário;liberação de acesso', 'Como solicito acesso a um sistema da empresa?', 'Na ConectaTech, o funcionário deve abrir um chamado para TI informando o nome do sistema e o tipo de acesso necessário. A solicitação precisa da aprovação do gestor responsável. A equipe de TI avalia o pedido e realiza a liberação conforme as permissões autorizadas.', 'Manual fictício de Tecnologia da Informação'),
    ('TI003', 'Tecnologia da Informação', 'Solicitação de equipamento', 'computador;notebook;monitor;teclado;mouse;equipamento', 'Como solicito um equipamento de trabalho?', 'Na ConectaTech, o funcionário deve abrir um chamado para TI descrevendo o equipamento necessário e a justificativa de uso. O gestor deve aprovar a solicitação. A equipe de TI verifica a disponibilidade e informa a forma de retirada ou entrega. A aprovação não garante disponibilidade imediata.', 'Manual fictício de Tecnologia da Informação'),
    ('FIN001', 'Financeiro', 'Prestação de contas', 'prestação de contas;despesas;comprovantes;relatório de gastos', 'Como faço a prestação de contas de uma viagem?', 'Na ConectaTech, o funcionário deve preencher o formulário de prestação de contas no portal interno e anexar os comprovantes das despesas realizadas. O gestor confere as informações e encaminha o registro ao Financeiro. Casos sem comprovantes ou fora das regras internas precisam de avaliação do Financeiro.', 'Manual fictício do Financeiro'),
    ('FIN002', 'Financeiro', 'Solicitação de pagamento', 'pagamento;fornecedor;nota fiscal;conta;pagamento de serviço', 'Como solicito o pagamento de um fornecedor?', 'Na ConectaTech, o solicitante deve registrar um pedido no portal interno, informar os dados do fornecedor e anexar a nota fiscal ou documento equivalente. O gestor responsável aprova o pedido antes do envio ao Financeiro. O prazo e a programação do pagamento são confirmados pelo setor após a conferência.', 'Manual fictício do Financeiro'),
    ('FIN003', 'Financeiro', 'Reembolso de despesas', 'reembolso;despesa;devolução de valor;gasto corporativo', 'Como solicito o reembolso de uma despesa de trabalho?', 'Na ConectaTech, o funcionário deve preencher a solicitação de reembolso no portal interno, descrever a finalidade da despesa e anexar os comprovantes. O gestor responsável analisa e aprova o pedido, que então é encaminhado ao Financeiro para conferência. A aprovação e o pagamento dependem da validação das informações.', 'Manual fictício do Financeiro'),
    ('ADM001', 'Administrativo', 'Solicitação de documentos', 'documento;declaração;comprovante;documentação;segunda via', 'Como solicito um documento administrativo?', 'Na ConectaTech, o funcionário deve abrir uma solicitação para o setor Administrativo, especificando o documento desejado, a finalidade e os dados necessários para sua emissão. O setor verifica a solicitação e informa se precisa de informações adicionais ou de aprovação.', 'Manual fictício Administrativo'),
    ('ADM002', 'Administrativo', 'Reserva de salas', 'sala;reserva;reunião;espaço;agendamento de sala', 'Como reservo uma sala para uma reunião?', 'Na ConectaTech, o funcionário deve consultar a agenda de salas no portal interno e selecionar um horário disponível. Ao registrar a reserva, deve informar data, horário, duração e finalidade da reunião. Se não houver disponibilidade, deve escolher outro horário ou entrar em contato com o setor Administrativo.', 'Manual fictício Administrativo'),
    ('ADM003', 'Administrativo', 'Solicitação de materiais', 'material;material de escritório;papel;caneta;suprimentos', 'Como solicito materiais de escritório?', 'Na ConectaTech, o funcionário deve registrar um pedido ao setor Administrativo, informando os materiais e as quantidades necessárias. O responsável verifica o estoque e informa a disponibilidade ou a previsão de atendimento. Pedidos fora dos itens usuais podem precisar de aprovação do gestor.', 'Manual fictício Administrativo')
ON CONFLICT (id) DO NOTHING;

COMMIT;

-- Verificações pós-importação (execute separadamente, se desejar):
-- 1) Total de artigos:
-- SELECT COUNT(*) AS total_artigos FROM public.knowledge_articles;
-- Resultado esperado em uma base vazia: 12.
--
-- 2) Distribuição por departamento:
-- SELECT departamento, COUNT(*) AS quantidade
-- FROM public.knowledge_articles
-- GROUP BY departamento
-- ORDER BY departamento;
-- Resultado esperado: 3 artigos por departamento.
--
-- 3) Conferência dos identificadores:
-- SELECT id, departamento, assunto, ativo
-- FROM public.knowledge_articles
-- ORDER BY id;
