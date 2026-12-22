-- =====================================================================
-- Migração 002: nova tabela de preços da Fio Nobre Barbearia
--   * categoria: 'avulso' (agendável) | 'adicional' (pedido no atendimento)
--                'mensal' (plano mensalista, contratado pelo WhatsApp)
--   * dias_semana: dias em que o serviço é atendido (0=seg ... 6=dom);
--                  NULL = todos os dias de funcionamento
--   * ordem: posição de exibição no site
-- Os serviços antigos são DESATIVADOS (não apagados), para manter o
-- histórico dos agendamentos que já apontam para eles.
-- Rode UMA vez em bancos criados antes desta versão.
-- =====================================================================
USE barbearia;

ALTER TABLE servicos
  ADD COLUMN categoria   ENUM('avulso','adicional','mensal') NOT NULL DEFAULT 'avulso' AFTER duracao_min,
  ADD COLUMN dias_semana VARCHAR(20) NULL AFTER categoria,
  ADD COLUMN ordem       SMALLINT    NOT NULL DEFAULT 0 AFTER dias_semana;

-- Desativa a tabela antiga
UPDATE servicos SET ativo = 0 WHERE ativo = 1;

-- Nova tabela de preços
INSERT INTO servicos (nome, descricao, badge, preco, duracao_min, categoria, dias_semana, ordem) VALUES
  ('Corte de Cabelo (Terça a Quinta)',   NULL, NULL,        25.00, 30, 'avulso',    '1,2,3', 10),
  ('Corte de Cabelo (Sexta a Domingo)',  NULL, NULL,        30.00, 30, 'avulso',    '4,5,6', 20),
  ('Corte + Barba (Terça a Domingo)',    NULL, NULL,        35.00, 45, 'avulso',    NULL,    30),
  ('Limpeza de Pele com Máscara Black',  NULL, NULL,        15.00, 30, 'avulso',    NULL,    50),
  ('Sobrancelhas',
     'Peça na hora do atendimento, junto com o seu serviço.',
                                               'Adicional', 5.00, 10, 'adicional', NULL,    40),
  ('Corte + Barba (Mensal)',  NULL, '4 ao mês', 100.00, 45, 'mensal', NULL, 60),
  ('Apenas Corte (Mensal)',   NULL, '4 ao mês',  90.00, 30, 'mensal', NULL, 70);
