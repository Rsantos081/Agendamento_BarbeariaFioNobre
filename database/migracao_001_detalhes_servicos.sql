-- =====================================================================
-- Migração 001: descrição, selo (badge) e tempo estimado nos serviços
-- Rode UMA vez em bancos criados antes desta versão.
-- =====================================================================
USE barbearia;

ALTER TABLE servicos
  ADD COLUMN descricao   VARCHAR(255) NULL AFTER nome,
  ADD COLUMN badge       VARCHAR(30)  NULL AFTER descricao,
  ADD COLUMN duracao_min SMALLINT     NOT NULL DEFAULT 30 AFTER preco;

UPDATE servicos SET
  descricao = 'Corte na tesoura ou máquina, com acabamento e finalização.',
  badge = NULL,
  duracao_min = 30
WHERE nome = 'Corte de cabelo';

UPDATE servicos SET
  descricao = 'Corte completo com design e alinhamento da sobrancelha.',
  badge = NULL,
  duracao_min = 40
WHERE nome = 'Corte + sobrancelha';

UPDATE servicos SET
  descricao = 'O pacote completo: corte, barba com toalha quente e sobrancelha.',
  badge = 'Mais pedido',
  duracao_min = 45
WHERE nome = 'Corte + barba + sobrancelha';
