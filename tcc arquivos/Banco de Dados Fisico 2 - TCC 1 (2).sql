CREATE TABLE usuario (
    id_usuario INT PRIMARY KEY,
    nome VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    senha VARCHAR(100) NOT NULL,
    status VARCHAR(30) NOT NULL,
    nivel_permissao INT NOT NULL
);

CREATE TABLE produto (
    id_produto INT PRIMARY KEY,
    nome VARCHAR(100) NOT NULL,
    preco_venda DECIMAL(10, 2) NOT NULL,
    estoque_minimo INT NOT NULL,
    estoque_maximo INT NOT NULL,
    estoque_atual INT NOT NULL,
    descricao VARCHAR(150),
    codigo_sku VARCHAR(50) NOT NULL UNIQUE
);

CREATE TABLE fornecedor (
    id_fornecedor INT PRIMARY KEY,
    nome VARCHAR(100) NOT NULL,
    cnpj CHAR(14) NOT NULL UNIQUE,
    telefone VARCHAR(15),
    email VARCHAR(100)
);

CREATE TABLE estoque (
    id_estoque INT PRIMARY KEY,
    localizacao VARCHAR(100) NOT NULL
);

CREATE TABLE movimentacao_estoque (
    id_movimentacao INT PRIMARY KEY,
    tipo VARCHAR(20) NOT NULL,
    quantidade INT NOT NULL,
    motivo VARCHAR(150) NOT NULL,
    data_hora DATETIME NOT NULL,
    fk_usuario_id_usuario INT NOT NULL,
    CONSTRAINT FK_movimentacao_estoque_usuario FOREIGN KEY (fk_usuario_id_usuario)
        REFERENCES usuario (id_usuario) ON DELETE CASCADE
);

CREATE TABLE pedido_venda (
    id_pedido INT PRIMARY KEY,
    data_pedido DATE NOT NULL,
    tipo VARCHAR(30) NOT NULL,
    status VARCHAR(30) NOT NULL,
    valor_atual DECIMAL(10, 2) NOT NULL
);

CREATE TABLE item_pedido (
    id_item INT PRIMARY KEY,
    quantidade INT NOT NULL,
    valor_unitario DECIMAL(10, 2) NOT NULL
);

CREATE TABLE pagamento (
    id_pagamento INT PRIMARY KEY,
    forma_pagamento VARCHAR(30) NOT NULL,
    valor DECIMAL(10, 2) NOT NULL,
    parcela INT NOT NULL DEFAULT 1,
    data_pagamento DATE NOT NULL,
    fk_pedido_venda_id_pedido INT NOT NULL,
    CONSTRAINT FK_pagamento_pedido_venda FOREIGN KEY (fk_pedido_venda_id_pedido)
        REFERENCES pedido_venda (id_pedido) ON DELETE CASCADE
);

CREATE TABLE nota_fiscal (
    id_nota INT PRIMARY KEY,
    numero_nota VARCHAR(30) NOT NULL,
    tipo_nota VARCHAR(20) NOT NULL,
    data_emissao DATE NOT NULL,
    xml TEXT,
    fk_pedido_venda_id_pedido INT NOT NULL,
    CONSTRAINT FK_nota_fiscal_pedido_venda FOREIGN KEY (fk_pedido_venda_id_pedido)
        REFERENCES pedido_venda (id_pedido) ON DELETE CASCADE
);

CREATE TABLE pedido_compra (
    id_pedido_compra INT PRIMARY KEY,
    data_pedido DATE NOT NULL,
    previsao_entrega DATE,
    status VARCHAR(30) NOT NULL
);

CREATE TABLE cotacao (
    id_cotacao INT PRIMARY KEY,
    prazo_validade DATE NOT NULL,
    data_criacao DATE NOT NULL,
    fk_fornecedor_id_fornecedor INT NOT NULL,
    CONSTRAINT FK_cotacao_fornecedor FOREIGN KEY (fk_fornecedor_id_fornecedor)
        REFERENCES fornecedor (id_fornecedor) ON DELETE RESTRICT
);

CREATE TABLE auditoria (
    id_auditoria INT PRIMARY KEY,
    data_hora DATETIME NOT NULL,
    acao_realizada VARCHAR(150) NOT NULL,
    ip VARCHAR(45),
    dados_antes TEXT,
    dados_depois TEXT,
    fk_usuario_id_usuario INT NOT NULL,
    CONSTRAINT FK_auditoria_usuario FOREIGN KEY (fk_usuario_id_usuario)
        REFERENCES usuario (id_usuario) ON DELETE CASCADE
);

CREATE TABLE gerencia (
    fk_movimentacao_estoque_id_movimentacao INT NOT NULL,
    fk_produto_id_produto INT NOT NULL,
    PRIMARY KEY (fk_movimentacao_estoque_id_movimentacao, fk_produto_id_produto),
    CONSTRAINT FK_gerencia_movimentacao FOREIGN KEY (fk_movimentacao_estoque_id_movimentacao)
        REFERENCES movimentacao_estoque (id_movimentacao) ON DELETE RESTRICT,
    CONSTRAINT FK_gerencia_produto FOREIGN KEY (fk_produto_id_produto)
        REFERENCES produto (id_produto) ON DELETE RESTRICT
);

CREATE TABLE fornece (
    fk_fornecedor_id_fornecedor INT NOT NULL,
    fk_produto_id_produto INT NOT NULL,
    PRIMARY KEY (fk_fornecedor_id_fornecedor, fk_produto_id_produto),
    CONSTRAINT FK_fornece_fornecedor FOREIGN KEY (fk_fornecedor_id_fornecedor)
        REFERENCES fornecedor (id_fornecedor) ON DELETE RESTRICT,
    CONSTRAINT FK_fornece_produto FOREIGN KEY (fk_produto_id_produto)
        REFERENCES produto (id_produto) ON DELETE RESTRICT
);

CREATE TABLE possui_produto (
    fk_produto_id_produto INT NOT NULL,
    fk_item_pedido_id_item INT NOT NULL,
    PRIMARY KEY (fk_produto_id_produto, fk_item_pedido_id_item),
    CONSTRAINT FK_possui_prod_produto FOREIGN KEY (fk_produto_id_produto)
        REFERENCES produto (id_produto) ON DELETE RESTRICT,
    CONSTRAINT FK_possui_prod_item FOREIGN KEY (fk_item_pedido_id_item)
        REFERENCES item_pedido (id_item) ON DELETE RESTRICT
);

CREATE TABLE possui_venda (
    fk_pedido_venda_id_pedido INT NOT NULL,
    fk_item_pedido_id_item INT NOT NULL,
    PRIMARY KEY (fk_pedido_venda_id_pedido, fk_item_pedido_id_item),
    CONSTRAINT FK_possui_venda_pedido FOREIGN KEY (fk_pedido_venda_id_pedido)
        REFERENCES pedido_venda (id_pedido) ON DELETE RESTRICT,
    CONSTRAINT FK_possui_venda_item FOREIGN KEY (fk_item_pedido_id_item)
        REFERENCES item_pedido (id_item) ON DELETE RESTRICT
);

CREATE TABLE convoca (
    fk_pedido_compra_id_pedido_compra INT NOT NULL,
    fk_fornecedor_id_fornecedor INT NOT NULL,
    PRIMARY KEY (fk_pedido_compra_id_pedido_compra, fk_fornecedor_id_fornecedor),
    CONSTRAINT FK_convoca_pedido_compra FOREIGN KEY (fk_pedido_compra_id_pedido_compra)
        REFERENCES pedido_compra (id_pedido_compra) ON DELETE RESTRICT,
    CONSTRAINT FK_convoca_fornecedor FOREIGN KEY (fk_fornecedor_id_fornecedor)
        REFERENCES fornecedor (id_fornecedor) ON DELETE RESTRICT
);

DELIMITER $$

CREATE TRIGGER trg_falta_item
AFTER UPDATE ON produto
FOR EACH ROW
BEGIN
IF NEW.estoque_atual <= NEW.estoque_minimo AND OLD.estoque_atual > NEW.estoque_minimo THEN
INSERT INTO auditoria (
data_hora,
acao_realizada,
dados_antes,
dados_depois
)
VALUES (
NOW(),
CONCAT('FALTA DE ITEM - Produto: ', NEW.nome, ' (ID: ', NEW.id_produto, ')'),
CONCAT('Estoque antes: ', OLD.estoque_atual),
CONCAT('Estoque agora: ', NEW.estoque_atual)
);
END IF;
END$$

DELIMITER ;