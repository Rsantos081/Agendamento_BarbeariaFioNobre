-- =====================================================================
-- Migração 003: expiração de pedidos pendentes e bloqueio de login
--   * status 'expirado': pedido não confirmado a tempo (libera o horário)
--   * tentativas_login: conta senhas erradas por usuário
-- ATENÇÃO: depois desta migração, os pedidos pendentes feitos há mais de
-- 2 horas passam a 'expirado' assim que o sistema novo for aberto.
-- Confirme antes os que ainda valem.
-- Rode UMA vez em bancos criados antes desta versão.
-- =====================================================================
USE barbearia;

ALTER TABLE agendamentos
  MODIFY COLUMN status ENUM('pendente','confirmado','cancelado','expirado') NOT NULL DEFAULT 'pendente',
  ADD KEY idx_whatsapp (cliente_whatsapp),
  ADD KEY idx_status (status);

CREATE TABLE IF NOT EXISTS tentativas_login (
  usuario    VARCHAR(50) NOT NULL PRIMARY KEY,
  falhas     INT         NOT NULL DEFAULT 0,
  ultima_em  DATETIME    NOT NULL
) ENGINE=InnoDB;
