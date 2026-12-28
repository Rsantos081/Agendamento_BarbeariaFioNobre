-- =====================================================================
-- Schema do sistema de agendamento da barbearia (MySQL 8+)
-- =====================================================================
CREATE DATABASE IF NOT EXISTS barbearia
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE barbearia;

-- ---------------------------------------------------------------------
-- Administradores (barbeiros) - senha guardada apenas como hash
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS admins (
  id          INT AUTO_INCREMENT PRIMARY KEY,
  usuario     VARCHAR(50)  NOT NULL UNIQUE,
  senha_hash  VARCHAR(255) NOT NULL,
  criado_em   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Serviços oferecidos
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS servicos (
  id        INT AUTO_INCREMENT PRIMARY KEY,
  nome         VARCHAR(100)  NOT NULL,
  descricao    VARCHAR(255)  NULL,
  badge        VARCHAR(30)   NULL,
  preco        DECIMAL(8,2)  NOT NULL,
  duracao_min  SMALLINT      NOT NULL DEFAULT 30,
  -- avulso = agendável | adicional = pedido no atendimento | mensal = plano mensalista
  categoria    ENUM('avulso','adicional','mensal') NOT NULL DEFAULT 'avulso',
  dias_semana  VARCHAR(20)   NULL,            -- "1,2,3" (0=seg ... 6=dom); NULL = todos os dias abertos
  ordem        SMALLINT      NOT NULL DEFAULT 0,
  ativo        TINYINT(1)    NOT NULL DEFAULT 1
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Agendamentos
--   slot_ativo = 1 quando pendente/confirmado, NULL quando cancelado/expirado.
--   O índice UNIQUE (data, hora, slot_ativo) garante, no próprio banco,
--   que só exista UM agendamento ativo por horário. Como o MySQL aceita
--   vários NULL num índice único, os cancelados não bloqueiam o slot.
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS agendamentos (
  id                INT AUTO_INCREMENT PRIMARY KEY,
  cliente_nome      VARCHAR(100) NOT NULL,
  cliente_whatsapp  VARCHAR(20)  NOT NULL,
  servico_id        INT          NOT NULL,
  data              DATE         NOT NULL,
  hora              TIME         NOT NULL,
  status            ENUM('pendente','confirmado','cancelado','expirado') NOT NULL DEFAULT 'pendente',
  slot_ativo        TINYINT AS (IF(status IN ('pendente','confirmado'), 1, NULL)) STORED,
  criado_em         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  atualizado_em     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  CONSTRAINT fk_agendamento_servico FOREIGN KEY (servico_id) REFERENCES servicos(id),
  UNIQUE KEY uq_slot_ativo (data, hora, slot_ativo),
  KEY idx_data_status (data, status),
  KEY idx_whatsapp (cliente_whatsapp),
  KEY idx_status (status)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Senhas erradas por usuário (bloqueio temporário do login)
-- ---------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS tentativas_login (
  usuario    VARCHAR(50) NOT NULL PRIMARY KEY,
  falhas     INT         NOT NULL DEFAULT 0,
  ultima_em  DATETIME    NOT NULL
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- Tabela de preços da Fio Nobre Barbearia
-- ---------------------------------------------------------------------
INSERT INTO servicos (nome, descricao, badge, preco, duracao_min, categoria, dias_semana, ordem)
SELECT * FROM (
  SELECT 'Corte de Cabelo (Terça a Quinta)' AS nome, NULL AS descricao, NULL AS badge,
         25.00 AS preco, 30 AS duracao_min, 'avulso' AS categoria, '1,2,3' AS dias_semana, 10 AS ordem UNION ALL
  SELECT 'Corte de Cabelo (Sexta a Domingo)', NULL, NULL, 30.00, 30, 'avulso', '4,5,6', 20 UNION ALL
  SELECT 'Corte + Barba (Terça a Domingo)',   NULL, NULL, 35.00, 45, 'avulso', NULL,    30 UNION ALL
  SELECT 'Sobrancelhas', 'Peça na hora do atendimento, junto com o seu serviço.',
         'Adicional', 5.00, 10, 'adicional', NULL, 40 UNION ALL
  SELECT 'Limpeza de Pele com Máscara Black', NULL, NULL, 15.00, 30, 'avulso', NULL, 50 UNION ALL
  SELECT 'Corte + Barba (Mensal)', NULL, '4 ao mês', 100.00, 45, 'mensal', NULL, 60 UNION ALL
  SELECT 'Apenas Corte (Mensal)',  NULL, '4 ao mês',  90.00, 30, 'mensal', NULL, 70
) AS s
WHERE NOT EXISTS (SELECT 1 FROM servicos);
