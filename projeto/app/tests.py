from datetime import datetime, timedelta, date, time
from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.utils import timezone

from .forms import (
    TributacaoImpostosForm,
    RelatorioVendasForm,
    FornecedorCadastro,
    ProdutoCadastro,
    UsuarioCadastroForm,
    FinalizarVendaForm,
)
from .models import (
    Produto,
    Fornecedor,
    Categoria,
    Cliente,
    Venda,
    ItemVenda,
    AgendamentoPedido,
)

Usuario = get_user_model()


def criar_usuario_teste(email, password='123', role='ADMINISTRADOR', username=None, first_name='Teste', last_name='Usuario'):
    return Usuario.objects.create_user(
        username=username or email,
        email=email,
        password=password,
        role=role,
        first_name=first_name,
        last_name=last_name,
    )


def criar_fornecedor_teste(nome="Distribuidora de Ferragens S/A", cnpj="12345678000199", telefone="19999999999"):
    return Fornecedor.objects.create(
        nome=nome,
        CNPJ=cnpj,
        telefone=telefone,
    )


def criar_produto_teste(
    fornecedor,
    nome="Parafuso Sextavado",
    codigo_barras="7891234567890",
    preco_custo=Decimal('10.00'),
    preco_venda=Decimal('15.00'),
    quantidade=100,
    estoque_maximo=200,
    categoria="Ferragens",
):
    return Produto.objects.create(
        nome=nome,
        codigo_barras=codigo_barras,
        preco_custo=preco_custo,
        preco_venda=preco_venda,
        quantidade=quantidade,
        estoque_maximo=estoque_maximo,
        fornecedor=fornecedor,
        categoria=categoria,
    )


# ==============================================================================
# CT01: Login com dados válidos
# ==============================================================================
class CT01LoginDadosValidosTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='miguel@logaritmo.com', password='SenhaForte123', role='ADMINISTRADOR')

    def test_ct01_1_login_com_credenciais_validas_redireciona_para_dashboard(self):
        response = self.client.post(reverse('app:login'), {'email': 'miguel@logaritmo.com', 'senha': 'SenhaForte123'})
        self.assertRedirects(response, reverse('app:dashboard'))

    def test_ct01_2_login_autentica_usuario_na_sessao(self):
        self.client.post(reverse('app:login'), {'email': 'miguel@logaritmo.com', 'senha': 'SenhaForte123'})
        self.assertIn('_auth_user_id', self.client.session)

    def test_ct01_3_usuario_ja_autenticado_acessando_login_vai_direto_ao_dashboard(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse('app:login'))
        self.assertRedirects(response, reverse('app:dashboard'))


# ==============================================================================
# CT02: Login com senha inválida
# ==============================================================================
class CT02LoginSenhaInvalidaTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='miguel@logaritmo.com', password='SenhaCorreta123')

    def test_ct02_1_login_com_senha_errada_exibe_mensagem_erro(self):
        response = self.client.post(reverse('app:login'), {'email': 'miguel@logaritmo.com', 'senha': 'SenhaErrada'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'E-mail ou senha inválidos.')

    def test_ct02_2_login_com_senha_errada_nao_autentica_sessao(self):
        self.client.post(reverse('app:login'), {'email': 'miguel@logaritmo.com', 'senha': 'SenhaErrada'})
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_ct02_3_login_com_email_inexistente_bloqueia_acesso(self):
        response = self.client.post(reverse('app:login'), {'email': 'naoexiste@logaritmo.com', 'senha': '123'})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'E-mail ou senha inválidos.')


# ==============================================================================
# CT03: Login com campos vazios
# ==============================================================================
class CT03LoginCamposVaziosTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='miguel@logaritmo.com', password='SenhaCorreta123')

    def test_ct03_1_submit_com_email_e_senha_vazios_nao_autentica(self):
        response = self.client.post(reverse('app:login'), {'email': '', 'senha': ''})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_ct03_2_submit_apenas_com_email_e_senha_vazia_retorna_erro(self):
        response = self.client.post(reverse('app:login'), {'email': 'miguel@logaritmo.com', 'senha': ''})
        self.assertContains(response, 'E-mail ou senha inválidos.')

    def test_ct03_3_formulario_html_possui_campos_email_e_senha(self):
        response = self.client.get(reverse('app:index'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="email"')
        self.assertContains(response, 'name="senha"')


# ==============================================================================
# CT04: Bloqueio de rota privada
# ==============================================================================
class CT04BloqueioRotaPrivadaTest(TestCase):
    def test_ct04_1_acesso_anonimo_em_estoque_redireciona_para_login(self):
        response = self.client.get(reverse('app:controle'))
        self.assertRedirects(response, reverse('app:index'))

    def test_ct04_2_acesso_anonimo_em_caixa_redireciona_para_login(self):
        response = self.client.get(reverse('app:caixa'))
        self.assertRedirects(response, reverse('app:index'))

    def test_ct04_3_acesso_anonimo_em_compras_redireciona_para_login(self):
        response = self.client.get(reverse('app:painel'))
        self.assertRedirects(response, reverse('app:index'))


# ==============================================================================
# CT05: Cadastro de novo usuário
# ==============================================================================
class CT05CadastroNovoUsuarioTest(TestCase):
    def test_ct05_1_cadastro_valido_cria_usuario_e_redireciona_para_login(self):
        payload = {
            'first_name': 'Carlos',
            'last_name': 'Silva',
            'username': 'carlos@logaritmo.com',
            'email': 'carlos@logaritmo.com',
            'role': 'ESTOQUE',
            'password1': 'SenhaForte@2026',
            'password2': 'SenhaForte@2026',
        }
        response = self.client.post(reverse('app:cadastro'), payload, follow=True)
        self.assertIn(response.status_code, [200, 302])
        self.assertTrue(Usuario.objects.filter(email='carlos@logaritmo.com').exists())

    def test_ct05_2_senha_salva_com_criptografia_hash(self):
        user = criar_usuario_teste(email='hash@logaritmo.com', password='MinhaSenhaSecreta')
        self.assertNotEqual(user.password, 'MinhaSenhaSecreta')
        self.assertTrue(user.check_password('MinhaSenhaSecreta'))

    def test_ct05_3_cadastro_com_senhas_divergentes_nao_salva_usuario(self):
        payload = {
            'first_name': 'Ana',
            'last_name': 'Lima',
            'username': 'ana@logaritmo.com',
            'email': 'ana@logaritmo.com',
            'role': 'VENDEDOR',
            'password1': 'SenhaForte@2026',
            'password2': 'OutraSenha@2026',
        }
        response = self.client.post(reverse('app:cadastro'), payload)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Usuario.objects.filter(email='ana@logaritmo.com').exists())


# ==============================================================================
# CT06: Busca de produto (sucesso)
# ==============================================================================
class CT06BuscaProdutoSucessoTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='estoque@logaritmo.com', role='ESTOQUE')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(
            self.fornecedor,
            nome="Serra Circular",
            codigo_barras="7899998887776",
            quantidade=14,
            preco_venda=Decimal('350.00'),
        )
        self.client.force_login(self.user)

    def test_ct06_1_busca_por_codigo_barras_exato_retorna_produto(self):
        response = self.client.get(reverse('app:item'), {'codigo_barras': '7899998887776'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['produto'], self.produto)

    def test_ct06_2_busca_por_codigo_interno_retorna_produto(self):
        response = self.client.get(reverse('app:item'), {'codigo_interno': f'#{self.produto.id}'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['produto'], self.produto)

    def test_ct06_3_detalhe_exibe_nome_e_quantidade_disponivel(self):
        response = self.client.get(reverse('app:item_detalhe', args=[self.produto.id]))
        self.assertContains(response, 'Serra Circular')
        self.assertContains(response, '14')


# ==============================================================================
# CT07: Busca de produto (falha)
# ==============================================================================
class CT07BuscaProdutoFalhaTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='estoque@logaritmo.com', role='ESTOQUE')
        self.client.force_login(self.user)

    def test_ct07_1_busca_codigo_barras_inexistente_retorna_none_sem_erro(self):
        response = self.client.get(reverse('app:item'), {'codigo_barras': '0000000000000'})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context['produto'])

    def test_ct07_2_busca_codigo_interno_inexistente_nao_gera_excecao(self):
        response = self.client.get(reverse('app:item'), {'codigo_interno': '#999999'})
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.context['produto'])

    def test_ct07_3_busca_na_tabela_estoque_por_termo_inexistente_retorna_lista_vazia(self):
        response = self.client.get(reverse('app:controle'), {'busca': 'ItemQueNaoExisteXYZ'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['produtos'].count(), 0)


# ==============================================================================
# CT08: Geração de etiquetas (válida)
# ==============================================================================
class CT08GeracaoEtiquetasValidaTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='estoque@logaritmo.com', role='ESTOQUE')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(self.fornecedor, nome="Martelo Unha", preco_venda=Decimal('45.00'))
        self.client.force_login(self.user)

    def test_ct08_1_gera_quantidade_10_etiquetas_para_produto(self):
        response = self.client.post(
            reverse('app:etiquetas'),
            {'produto_id': self.produto.id, 'qtd_etiquetas': '10', 'imprimir': '1'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['qtd_etiquetas'], 10)
        self.assertTrue(response.context['imprimir'])

    def test_ct08_2_etiqueta_exibe_nome_e_preco_do_produto(self):
        response = self.client.post(
            reverse('app:etiquetas'),
            {'produto_id': self.produto.id, 'qtd_etiquetas': '1'},
        )
        self.assertContains(response, 'Martelo Unha')
        self.assertContains(response, '45,00')

    def test_ct08_3_filtro_de_busca_na_tela_de_etiquetas_encontra_produto(self):
        response = self.client.get(reverse('app:etiquetas'), {'busca_etiqueta': 'Martelo'})
        self.assertEqual(response.context['produto'], self.produto)


# ==============================================================================
# CT09: Geração de etiquetas (inválida)
# ==============================================================================
class CT09GeracaoEtiquetasInvalidaTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='estoque@logaritmo.com', role='ESTOQUE')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(self.fornecedor, nome="Alicate Universal")
        self.client.force_login(self.user)

    def test_ct09_1_quantidade_zero_normaliza_para_minimo_1(self):
        response = self.client.post(
            reverse('app:etiquetas'),
            {'produto_id': self.produto.id, 'qtd_etiquetas': '0'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['qtd_etiquetas'], 1)

    def test_ct09_2_quantidade_vazia_normaliza_para_minimo_1(self):
        response = self.client.post(
            reverse('app:etiquetas'),
            {'produto_id': self.produto.id, 'qtd_etiquetas': ''},
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['qtd_etiquetas'], 1)

    def test_ct09_3_quantidade_negativa_normaliza_para_minimo_1(self):
        response = self.client.post(
            reverse('app:etiquetas'),
            {'produto_id': self.produto.id, 'qtd_etiquetas': '-5'},
        )
        self.assertEqual(response.context['qtd_etiquetas'], 1)


# ==============================================================================
# CT10: Adicionar item no PDV
# ==============================================================================
class CT10AdicionarItemPDVTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(
            self.fornecedor,
            nome="Tinta Acrílica",
            codigo_barras="7895554443332",
            preco_custo=Decimal('50.00'),
            preco_venda=Decimal('85.00'),
            quantidade=10,
        )
        self.client.force_login(self.user)

    def test_ct10_1_adiciona_item_no_carrinho_usando_preco_venda(self):
        self.client.post(reverse('app:caixa'), {'acao': 'adicionar', 'codigo_barras': '7895554443332'})
        carrinho = self.client.session.get('carrinho', [])
        self.assertEqual(len(carrinho), 1)
        self.assertEqual(carrinho[0]['preco'], 85.00)

    def test_ct10_2_adicionar_mesmo_item_duas_vezes_incrementa_quantidade_e_subtotal(self):
        self.client.post(reverse('app:caixa'), {'acao': 'adicionar', 'codigo_barras': '7895554443332'})
        self.client.post(reverse('app:caixa'), {'acao': 'adicionar', 'codigo_barras': '7895554443332'})
        carrinho = self.client.session.get('carrinho', [])
        self.assertEqual(carrinho[0]['quantidade'], 2)
        self.assertEqual(carrinho[0]['subtotal'], 170.00)

    def test_ct10_3_total_compra_no_contexto_reflete_soma_dos_itens(self):
        self.client.post(reverse('app:caixa'), {'acao': 'adicionar', 'codigo_barras': '7895554443332'})
        response = self.client.get(reverse('app:caixa'))
        self.assertEqual(response.context['total_compra'], 85.00)


# ==============================================================================
# CT11: Adicionar item sem estoque
# ==============================================================================
class CT11AdicionarItemSemEstoqueTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.fornecedor = criar_fornecedor_teste()
        self.produto_zerado = criar_produto_teste(
            self.fornecedor,
            nome="Broca Aço Rápido",
            codigo_barras="7890001112223",
            quantidade=0,
        )
        self.client.force_login(self.user)

    def test_ct11_1_bloqueia_adicao_de_item_com_estoque_zero(self):
        self.client.post(reverse('app:caixa'), {'acao': 'adicionar', 'codigo_barras': '7890001112223'})
        carrinho = self.client.session.get('carrinho', [])
        self.assertEqual(len(carrinho), 0)

    def test_ct11_2_exibe_mensagem_de_falta_de_estoque(self):
        response = self.client.post(
            reverse('app:caixa'),
            {'acao': 'adicionar', 'codigo_barras': '7890001112223'},
            follow=True,
        )
        self.assertContains(response, 'está sem estoque!')

    def test_ct11_3_codigo_inexistente_tambem_nao_altera_carrinho(self):
        self.client.post(reverse('app:caixa'), {'acao': 'adicionar', 'codigo_barras': '9999999999999'})
        self.assertEqual(self.client.session.get('carrinho', []), [])


# ==============================================================================
# CT12: Cálculo automático de troco
# ==============================================================================
class CT12CalculoAutomaticoTrocoTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(self.fornecedor, preco_venda=Decimal('40.00'), quantidade=10)
        self.client.force_login(self.user)
        session = self.client.session
        session['carrinho'] = [{
            'produto_id': self.produto.id,
            'nome': self.produto.nome,
            'preco': 40.00,
            'quantidade': 1,
            'subtotal': 40.00,
        }]
        session.save()

    def test_ct12_1_calcula_troco_exato_de_10_reais(self):
        response = self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'dinheiro',
                'condicao_pagamento': 'avista',
                'valor_recebido': '50.00',
            },
            follow=True,
        )
        self.assertContains(response, 'Troco: R$ 10.00')

    def test_ct12_2_pagamento_exato_gera_troco_zero(self):
        self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'dinheiro',
                'condicao_pagamento': 'avista',
                'valor_recebido': '40.00',
            },
        )
        nota = self.client.session.get('nota_fiscal_venda')
        self.assertEqual(Venda.objects.count(), 1)
        self.assertIsNotNone(nota)
        self.assertEqual(nota['troco'], 0.0)

    def test_ct12_3_nota_fiscal_da_sessao_armazena_valor_recebido_e_troco(self):
        self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'dinheiro',
                'condicao_pagamento': 'avista',
                'valor_recebido': '50.00',
            },
        )
        nota = self.client.session.get('nota_fiscal_venda')
        self.assertIsNotNone(nota)
        self.assertEqual(nota['valor_recebido'], 50.00)
        self.assertEqual(nota['troco'], 10.00)


# ==============================================================================
# CT13: Finalizar venda vazia
# ==============================================================================
class CT13FinalizarVendaVaziaTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.client.force_login(self.user)

    def test_ct13_1_nao_cria_venda_quando_carrinho_esta_vazio(self):
        self.client.post(reverse('app:caixa'), {'acao': 'finalizar', 'forma_pagamento': 'pix'})
        self.assertEqual(Venda.objects.count(), 0)

    def test_ct13_2_exibe_alerta_nao_ha_itens_na_venda(self):
        response = self.client.post(
            reverse('app:caixa'),
            {'acao': 'finalizar', 'forma_pagamento': 'pix'},
            follow=True,
        )
        self.assertContains(response, 'Não há itens na venda atual!')

    def test_ct13_3_limpar_carrinho_vazio_mantem_sessao_consistente(self):
        response = self.client.post(reverse('app:caixa'), {'acao': 'limpar'}, follow=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.session.get('carrinho', []), [])


# ==============================================================================
# CT14: Finalizar venda com sucesso
# ==============================================================================
class CT14FinalizarVendaSucessoTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(self.fornecedor, preco_venda=Decimal('60.00'), quantidade=10)
        self.client.force_login(self.user)
        session = self.client.session
        session['carrinho'] = [{
            'produto_id': self.produto.id,
            'nome': self.produto.nome,
            'preco': 60.00,
            'quantidade': 3,
            'subtotal': 180.00,
        }]
        session.save()

    def test_ct14_1_grava_venda_e_item_venda_no_banco(self):
        self.client.post(
            reverse('app:caixa'),
            {'acao': 'finalizar', 'forma_pagamento': 'pix', 'condicao_pagamento': 'avista'},
        )
        self.assertEqual(Venda.objects.count(), 1)
        self.assertEqual(ItemVenda.objects.count(), 1)
        self.assertEqual(Venda.objects.first().valor_total, Decimal('180.00'))

    def test_ct14_2_da_baixa_automatica_no_estoque_do_produto(self):
        self.client.post(
            reverse('app:caixa'),
            {'acao': 'finalizar', 'forma_pagamento': 'pix', 'condicao_pagamento': 'avista'},
        )
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade, 7)

    def test_ct14_3_esvazia_carrinho_apos_finalizar_venda(self):
        self.client.post(
            reverse('app:caixa'),
            {'acao': 'finalizar', 'forma_pagamento': 'pix', 'condicao_pagamento': 'avista'},
        )
        self.assertEqual(self.client.session.get('carrinho', []), [])


# ==============================================================================
# CT15: Cadastro de fornecedor válido
# ==============================================================================
class CT15CadastroFornecedorValidoTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='compras@logaritmo.com', role='COMPRAS')
        self.client.force_login(self.user)

    def test_ct15_1_cadastra_fornecedor_com_cnpj_valido(self):
        response = self.client.post(
            reverse('app:cadastro_fornecedor'),
            {
                'nome': 'Aços Paulista Ltda',
                'CNPJ': '11.222.333/0001-81',
                'telefone': '1935410000',
                'email': 'contato@acospaulista.com.br',
                'categorias': 'Ferragens',
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Fornecedor.objects.filter(nome='Aços Paulista Ltda').exists())

    def test_ct15_2_fornecedor_cadastrado_aparece_no_painel_compras(self):
        criar_fornecedor_teste(nome="Fornecedor Visível", cnpj="11222333000181")
        response = self.client.get(reverse('app:painel'))
        self.assertContains(response, 'Fornecedor Visível')

    def test_ct15_3_rejeita_cnpj_com_digito_verificador_invalido(self):
        form = FornecedorCadastro(data={
            'nome': 'Empresa Inválida',
            'CNPJ': '11.222.333/0001-00',
            'telefone': '1935410000',
        })
        self.assertFalse(form.is_valid())
        self.assertIn('CNPJ', form.errors)


# ==============================================================================
# CT16: Cadastro de fornecedor duplicado
# ==============================================================================
class CT16CadastroFornecedorDuplicadoTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='compras@logaritmo.com', role='COMPRAS')
        self.client.force_login(self.user)
        criar_fornecedor_teste(nome="Fornecedor Original", cnpj="11.222.333/0001-81")

    def test_ct16_1_bloqueia_cadastro_com_mesmo_cnpj_formatado(self):
        response = self.client.post(
            reverse('app:cadastro_fornecedor'),
            {'nome': 'Fornecedor Clone', 'CNPJ': '11.222.333/0001-81', 'telefone': '19999998888'},
            follow=True,
        )
        self.assertEqual(Fornecedor.objects.count(), 1)
        self.assertContains(response, 'Já existe um fornecedor cadastrado com este CNPJ.')

    def test_ct16_2_bloqueia_cadastro_com_mesmo_cnpj_apenas_numeros(self):
        form = FornecedorCadastro(data={
            'nome': 'Fornecedor Sem Mascara',
            'CNPJ': '11222333000181',
            'telefone': '19999998888',
        })
        self.assertFalse(form.is_valid())

    def test_ct16_3_permite_cadastro_de_fornecedor_com_cnpj_diferente(self):
        form = FornecedorCadastro(data={
            'nome': 'Fornecedor Diferente',
            'CNPJ': '45.997.418/0001-53',
            'telefone': '19999997777',
        })
        self.assertTrue(form.is_valid())


# ==============================================================================
# CT17: Cálculo de tributação e formação de preço de venda
# ==============================================================================
class CT17TributacaoFormacaoPrecoTest(TestCase):
    def setUp(self):
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(
            self.fornecedor,
            preco_custo=Decimal('10.00'),
            preco_venda=Decimal('15.00'),
        )

    def test_ct17_1_calculo_tributacao_completo_salva_preco_197_94(self):
        payload = {
            'produto_id': self.produto.id,
            'calc_custo': 100.0,
            'calc_frete': 10.0,
            'calc_ipi': 10.0,
            'calc_icms': 18.0,
            'calc_pis': 1.65,
            'calc_cofins': 7.6,
            'calc_iss': 0.0,
            'calc_markup': 20.0,
        }
        form = TributacaoImpostosForm(data=payload)
        self.assertTrue(form.is_valid())
        produto_atualizado = form.processar_calculo(self.produto)
        self.assertEqual(float(produto_atualizado.preco_venda), 197.94)

    def test_ct17_2_trava_seguranca_impostos_maior_ou_igual_100_percento(self):
        payload = {
            'produto_id': self.produto.id,
            'calc_custo': 100.0,
            'calc_icms': 50.0,
            'calc_pis': 50.0,
            'calc_markup': 0.0,
        }
        form = TributacaoImpostosForm(data=payload)
        self.assertTrue(form.is_valid())
        produto_atualizado = form.processar_calculo(self.produto)
        self.assertEqual(float(produto_atualizado.preco_venda), 10000.0)

    def test_ct17_3_processamento_com_campos_opcionais_vazios(self):
        form = TributacaoImpostosForm(data={'produto_id': self.produto.id})
        self.assertTrue(form.is_valid())
        produto_atualizado = form.processar_calculo(self.produto)
        self.assertEqual(float(produto_atualizado.preco_venda), 0.0)


# ==============================================================================
# CT18: Cadastro de item sem foto
# ==============================================================================
class CT18CadastroItemSemFotoTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='compras@logaritmo.com', role='COMPRAS')
        self.fornecedor = criar_fornecedor_teste()
        self.client.force_login(self.user)

    def test_ct18_1_cadastra_produto_sem_anexar_foto_com_sucesso(self):
        response = self.client.post(
            reverse('app:painel'),
            {
                'nome_produto': 'Chave de Fenda',
                'fornecedor_id': self.fornecedor.id,
                'categoria': 'Ferramentas',
                'codigo_barras': '7891112223334',
                'preco_custo': '12.50',
                'quantidade': '20',
                'estoque_maximo': '50',
            },
        )
        self.assertEqual(response.status_code, 302)
        produto = Produto.objects.get(nome='Chave de Fenda')
        self.assertFalse(bool(produto.foto))

    def test_ct18_2_tela_detalhe_exibe_placeholder_sem_imagem_cadastrada(self):
        produto = criar_produto_teste(self.fornecedor, nome="Produto Sem Foto")
        user_est = criar_usuario_teste(email='est@logaritmo.com', role='ESTOQUE')
        self.client.force_login(user_est)
        response = self.client.get(reverse('app:item_detalhe', args=[produto.id]))
        self.assertContains(response, 'Sem Imagem Cadastrada')

    def test_ct18_3_form_produto_cadastro_valido_sem_arquivos(self):
        form = ProdutoCadastro(data={
            'nome': 'Trena 5m',
            'fornecedor': self.fornecedor.id,
            'preco_custo': '15.00',
            'quantidade': 10,
        })
        self.assertTrue(form.is_valid())


# ==============================================================================
# CT19: Atualização de orçamento
# ==============================================================================
class CT19AtualizacaoOrcamentoTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='admin@logaritmo.com', role='ADMINISTRADOR')
        self.fornecedor = criar_fornecedor_teste()
        # Produto com qtd 5 (<= 10) -> necessidade = (20 - 5) * 10 = 150.00
        criar_produto_teste(self.fornecedor, quantidade=5, preco_custo=Decimal('10.00'))
        self.client.force_login(self.user)

    def test_ct19_1_atualiza_orcamento_mensal_para_5000(self):
        response = self.client.post(reverse('app:dashboard'), {'novo_orcamento': '5000.00'})
        self.assertRedirects(response, reverse('app:dashboard'))
        self.assertEqual(self.client.session.get('orcamento_mensal'), 5000.00)

    def test_ct19_2_recalcula_saldo_disponivel_no_contexto_do_dashboard(self):
        self.client.post(reverse('app:dashboard'), {'novo_orcamento': '5000.00'})
        response = self.client.get(reverse('app:dashboard'))
        self.assertEqual(response.context['orcamento_definido'], 5000.00)
        self.assertEqual(response.context['total_gasto'], 150.00)
        self.assertEqual(response.context['saldo_disponivel'], 4850.00)

    def test_ct19_3_valor_padrao_do_orcamento_e_10000_quando_nao_alterado(self):
        response = self.client.get(reverse('app:dashboard'))
        self.assertEqual(response.context['orcamento_definido'], 10000.00)


# ==============================================================================
# CT20: Atualização de orçamento inválida
# ==============================================================================
class CT20AtualizacaoOrcamentoInvalidaTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='admin@logaritmo.com', role='ADMINISTRADOR')
        self.client.force_login(self.user)

    def test_ct20_1_rejeita_valor_negativo_no_orcamento(self):
        response = self.client.post(reverse('app:dashboard'), {'novo_orcamento': '-100.00'}, follow=True)
        self.assertContains(response, 'O orçamento mensal não pode ser negativo.')
        self.assertNotEqual(self.client.session.get('orcamento_mensal'), -100.00)

    def test_ct20_2_rejeita_texto_invalido_no_orcamento(self):
        response = self.client.post(reverse('app:dashboard'), {'novo_orcamento': 'abc'}, follow=True)
        self.assertContains(response, 'Valor inválido para o orçamento.')

    def test_ct20_3_permite_orcamento_igual_a_zero(self):
        self.client.post(reverse('app:dashboard'), {'novo_orcamento': '0'})
        self.assertEqual(self.client.session.get('orcamento_mensal'), 0.0)


# ==============================================================================
# CT21: Comparação financeira de vendas entre períodos
# ==============================================================================
class CT21ComparacaoFinanceiraVendasTest(TestCase):
    def setUp(self):
        self.data_1_str = '2026-11-01'
        self.data_2_str = '2026-11-02'
        v1 = Venda.objects.create(valor_total=Decimal('150.00'), forma_pagamento='PIX')
        v2 = Venda.objects.create(valor_total=Decimal('50.00'), forma_pagamento='Dinheiro')
        v3 = Venda.objects.create(valor_total=Decimal('300.00'), forma_pagamento='Dinheiro')

        d1 = timezone.make_aware(datetime.strptime(self.data_1_str, '%Y-%m-%d'))
        d2 = timezone.make_aware(datetime.strptime(self.data_2_str, '%Y-%m-%d'))
        Venda.objects.filter(id__in=[v1.id, v2.id]).update(data_venda=d1)
        Venda.objects.filter(id=v3.id).update(data_venda=d2)

    def test_ct21_1_calcula_diferenca_e_crescimento_50_porcento(self):
        form = RelatorioVendasForm(data={'data_1': self.data_1_str, 'data_2': self.data_2_str})
        self.assertTrue(form.is_valid())
        _, _, total_d1, total_d2, diferenca, percentual = form.processar_relatorio()
        self.assertEqual(total_d1, 200.00)
        self.assertEqual(total_d2, 300.00)
        self.assertEqual(diferenca, 100.00)
        self.assertEqual(percentual, 50.00)

    def test_ct21_2_trata_dia_anterior_sem_vendas_sem_divisao_por_zero(self):
        form = RelatorioVendasForm(data={'data_1': '2026-11-10', 'data_2': self.data_2_str})
        self.assertTrue(form.is_valid())
        _, _, total_vazio, total_d2, diferenca, percentual = form.processar_relatorio()
        self.assertEqual(total_vazio, 0.0)
        self.assertEqual(diferenca, 300.00)
        self.assertEqual(percentual, 100.00)

    def test_ct21_3_calcula_queda_percentual_negativa_quando_dia_2_menor(self):
        form = RelatorioVendasForm(data={'data_1': self.data_2_str, 'data_2': self.data_1_str})
        self.assertTrue(form.is_valid())
        _, _, total_d1, total_d2, diferenca, percentual = form.processar_relatorio()
        self.assertEqual(diferenca, -100.00)
        self.assertLess(percentual, 0)


# ==============================================================================
# CT22: Atualização de tributação e preço de item
# ==============================================================================
class CT22AtualizacaoTributacaoPrecoItemTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='compras@logaritmo.com', role='COMPRAS')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(self.fornecedor, preco_custo=Decimal('100.00'), preco_venda=Decimal('120.00'))
        self.client.force_login(self.user)

    def test_ct22_1_atualiza_preco_venda_ao_alterar_icms_de_18_para_19(self):
        self.client.post(
            reverse('app:painel'),
            {
                'produto_id': self.produto.id,
                'calc_custo': '100.00',
                'calc_frete': '0',
                'calc_ipi': '0',
                'calc_icms': '19',
                'calc_pis': '0',
                'calc_cofins': '0',
                'calc_iss': '0',
                'calc_markup': '0',
            },
        )
        self.produto.refresh_from_db()
        # 100 / (1 - 0.19) = 123.46
        self.assertEqual(self.produto.preco_venda, Decimal('123.46'))

    def test_ct22_2_exibe_mensagem_sucesso_com_novo_preco_atualizado(self):
        response = self.client.post(
            reverse('app:painel'),
            {
                'produto_id': self.produto.id,
                'calc_custo': '100.00',
                'calc_icms': '19',
                'calc_markup': '0',
            },
            follow=True,
        )
        self.assertContains(response, 'atualizado com sucesso para R$ 123.46!')

    def test_ct22_3_produto_inexistente_retorna_404(self):
        response = self.client.post(
            reverse('app:painel'),
            {'produto_id': 99999, 'calc_custo': '100.00', 'calc_markup': '10'},
        )
        self.assertEqual(response.status_code, 404)


# ==============================================================================
# CT23: Controle de acesso por perfil de usuário
# ==============================================================================
class CT23ControleAcessoPerfilUsuarioTest(TestCase):
    def setUp(self):
        self.vendedor = criar_usuario_teste(email='vendedor@logaritmo.com', role='VENDEDOR')
        self.estoque = criar_usuario_teste(email='estoque@logaritmo.com', role='ESTOQUE')
        self.admin = criar_usuario_teste(email='admin@logaritmo.com', role='ADMINISTRADOR')

    def test_ct23_1_vendedor_bloqueado_ao_acessar_caixa(self):
        self.client.force_login(self.vendedor)
        response = self.client.get(reverse('app:caixa'), follow=True)
        self.assertRedirects(response, reverse('app:dashboard'))
        self.assertContains(response, 'Acesso restrito ao Caixa (PDV).')

    def test_ct23_2_vendedor_bloqueado_ao_acessar_estoque(self):
        self.client.force_login(self.vendedor)
        response = self.client.get(reverse('app:controle'), follow=True)
        self.assertRedirects(response, reverse('app:dashboard'))
        self.assertContains(response, 'Acesso restrito ao setor de Estoque.')

    def test_ct23_3_administrador_tem_acesso_irrestrito_aos_modulos(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('app:controle')).status_code, 200)
        self.assertEqual(self.client.get(reverse('app:caixa')).status_code, 200)
        self.assertEqual(self.client.get(reverse('app:painel')).status_code, 200)


# ==============================================================================
# CT24: Busca de produto por termo parcial no atendimento/PDV
# ==============================================================================
class CT24BuscaProdutoTermoParcialTest(TestCase):
    def setUp(self):
        self.vendedor = criar_usuario_teste(email='vendedor@logaritmo.com', role='VENDEDOR')
        self.caixa = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(
            self.fornecedor,
            nome="Parafuso Sextavado Zincado",
            codigo_barras="7894445556667",
            quantidade=30,
        )

    def test_ct24_1_busca_parcial_na_tela_de_vendas_retorna_produto(self):
        self.client.force_login(self.vendedor)
        response = self.client.get(reverse('app:nova'), {'busca_produto': 'parafuso'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['produto'], self.produto)

    def test_ct24_2_busca_parcial_na_tabela_de_estoque_filtra_corretamente(self):
        user_est = criar_usuario_teste(email='est@logaritmo.com', role='ESTOQUE')
        self.client.force_login(user_est)
        response = self.client.get(reverse('app:controle'), {'busca': 'Sextavado'})
        self.assertIn(self.produto, response.context['produtos'])

    def test_ct24_3_adicao_por_nome_parcial_no_pdv_encontra_e_adiciona_item(self):
        self.client.force_login(self.caixa)
        self.client.post(reverse('app:caixa'), {'acao': 'adicionar', 'codigo_barras': 'Zincado'})
        carrinho = self.client.session.get('carrinho', [])
        self.assertEqual(len(carrinho), 1)
        self.assertEqual(carrinho[0]['produto_id'], self.produto.id)


# ==============================================================================
# CT25: Alerta visual de estoque baixo (atingindo ou abaixo do mínimo)
# ==============================================================================
class CT25AlertaVisualEstoqueBaixoTest(TestCase):
    def setUp(self):
        self.admin = criar_usuario_teste(email='admin@logaritmo.com', role='ADMINISTRADOR')
        self.fornecedor = criar_fornecedor_teste()
        self.produto_baixo = criar_produto_teste(self.fornecedor, nome="Regador Plástico", quantidade=8)
        self.produto_limite = criar_produto_teste(self.fornecedor, nome="Pá Quadrada", quantidade=10)
        self.client.force_login(self.admin)

    def test_ct25_1_identifica_item_abaixo_do_minimo_na_necessidade_de_compra(self):
        response = self.client.get(reverse('app:dashboard'))
        self.assertIn(self.produto_baixo, response.context['produtos_necessidade'])

    def test_ct25_2_identifica_item_exatamente_no_limite_minimo_10(self):
        response = self.client.get(reverse('app:dashboard'))
        self.assertIn(self.produto_limite, response.context['produtos_necessidade'])

    def test_ct25_3_exibe_quantidade_atual_destacada_no_dashboard(self):
        response = self.client.get(reverse('app:dashboard'))
        self.assertContains(response, 'Regador Plástico')
        self.assertContains(response, '8 UN')


# ==============================================================================
# CT26: Ausência de alerta de estoque baixo quando saldo está acima do mínimo
# ==============================================================================
class CT26AusenciaAlertaEstoqueNormalTest(TestCase):
    def setUp(self):
        self.user_est = criar_usuario_teste(email='estoque@logaritmo.com', role='ESTOQUE')
        self.fornecedor = criar_fornecedor_teste()
        self.produto_normal = criar_produto_teste(
            self.fornecedor,
            nome="Enxada Larga",
            quantidade=25,
            estoque_maximo=100,
        )
        self.client.force_login(self.user_est)

    def test_ct26_1_item_com_saldo_25_nao_entra_em_sobrecarga(self):
        response = self.client.get(reverse('app:controle'))
        self.assertNotIn(self.produto_normal, response.context['produtos_sobrecarga'])

    def test_ct26_2_item_com_saldo_25_nao_entra_em_necessidade_de_compra(self):
        admin = criar_usuario_teste(email='admin2@logaritmo.com', role='ADMINISTRADOR')
        self.client.force_login(admin)
        response = self.client.get(reverse('app:dashboard'))
        self.assertNotIn(self.produto_normal, response.context['produtos_necessidade'])

    def test_ct26_3_tabela_estoque_lista_item_normal_sem_aviso_sobrecarga(self):
        response = self.client.get(reverse('app:controle'))
        self.assertContains(response, 'Enxada Larga')
        self.assertNotContains(response, 'Aviso de sobrecarga de item')


# ==============================================================================
# CT27: Aviso de sobrecarga de item (acima do estoque máximo)
# ==============================================================================
class CT27AvisoSobrecargaItemTest(TestCase):
    def setUp(self):
        self.user_est = criar_usuario_teste(email='estoque@logaritmo.com', role='ESTOQUE')
        self.fornecedor = criar_fornecedor_teste()
        self.produto_sobrecarga = criar_produto_teste(
            self.fornecedor,
            nome="Cimento CP-II",
            quantidade=55,
            estoque_maximo=50,
        )
        self.client.force_login(self.user_est)

    def test_ct27_1_exibe_aviso_visual_de_sobrecarga_na_tabela_de_estoque(self):
        response = self.client.get(reverse('app:controle'))
        self.assertIn(self.produto_sobrecarga, response.context['produtos_sobrecarga'])
        self.assertContains(response, 'Aviso de sobrecarga de item')

    def test_ct27_2_quantidade_igual_ao_estoque_maximo_nao_gera_sobrecarga(self):
        self.produto_sobrecarga.quantidade = 50
        self.produto_sobrecarga.save()
        response = self.client.get(reverse('app:controle'))
        self.assertNotIn(self.produto_sobrecarga, response.context['produtos_sobrecarga'])

    def test_ct27_3_atualizar_estoque_maximo_pela_view_elimina_sobrecarga(self):
        self.client.post(
            reverse('app:controle'),
            {'produto_id': self.produto_sobrecarga.id, 'novo_estoque_maximo': '80'},
        )
        self.produto_sobrecarga.refresh_from_db()
        self.assertEqual(self.produto_sobrecarga.estoque_maximo, 80)


# ==============================================================================
# CT28: Cadastro de múltiplos usuários para a mesma função
# ==============================================================================
class CT28MultiplosUsuariosMesmaFuncaoTest(TestCase):
    def setUp(self):
        self.vendedor_1 = criar_usuario_teste(email='vend1@logaritmo.com', password='SenhaV1', role='VENDEDOR')

    def test_ct28_1_permite_cadastrar_segundo_usuario_com_mesma_role_vendedor(self):
        payload = {
            'first_name': 'Segundo',
            'last_name': 'Vendedor',
            'username': 'vend2@logaritmo.com',
            'email': 'vend2@logaritmo.com',
            'role': 'VENDEDOR',
            'password1': 'SenhaV2@2026',
            'password2': 'SenhaV2@2026',
        }
        response = self.client.post(reverse('app:cadastro'), payload)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Usuario.objects.filter(role='VENDEDOR').count(), 2)

    def test_ct28_2_ambos_usuarios_realizam_login_com_suas_proprias_credenciais(self):
        criar_usuario_teste(email='vend2@logaritmo.com', password='SenhaV2@2026', role='VENDEDOR')
        r1 = self.client.post(reverse('app:login'), {'email': 'vend1@logaritmo.com', 'senha': 'SenhaV1'})
        self.assertRedirects(r1, reverse('app:dashboard'))
        self.client.logout()
        r2 = self.client.post(reverse('app:login'), {'email': 'vend2@logaritmo.com', 'senha': 'SenhaV2@2026'})
        self.assertRedirects(r2, reverse('app:dashboard'))

    def test_ct28_3_usuarios_possuem_hashes_de_senha_independentes(self):
        v2 = criar_usuario_teste(email='vend2@logaritmo.com', password='SenhaV2@2026', role='VENDEDOR')
        self.assertNotEqual(self.vendedor_1.password, v2.password)


# ==============================================================================
# CT29: Pagamento parcelado no cartão de crédito dentro do limite sem juros
# ==============================================================================
class CT29PagamentoParceladoDentroLimiteTest(TestCase):
    def setUp(self):
        self.caixa = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(self.fornecedor, preco_venda=Decimal('600.00'), quantidade=5)
        self.client.force_login(self.caixa)
        session = self.client.session
        session['carrinho'] = [{
            'produto_id': self.produto.id,
            'nome': self.produto.nome,
            'preco': 600.00,
            'quantidade': 1,
            'subtotal': 600.00,
        }]
        session['max_parcelas_sem_juros'] = 12
        session.save()

    def test_ct29_1_finaliza_venda_parcelada_em_6x_de_100_sem_juros(self):
        response = self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'credito',
                'condicao_pagamento': 'parcelado',
                'parcelas': '6',
            },
            follow=True,
        )
        self.assertContains(response, 'Parcelado - 6x de R$ 100.00 sem juros')
        self.assertEqual(Venda.objects.count(), 1)

    def test_ct29_2_nota_fiscal_registra_parcelas_e_valor_parcela(self):
        self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'credito',
                'condicao_pagamento': 'parcelado',
                'parcelas': '6',
            },
        )
        nota = self.client.session.get('nota_fiscal_venda')
        self.assertEqual(nota['parcelas'], 6)
        self.assertEqual(nota['valor_parcela'], 100.00)
        self.assertTrue(nota['sem_juros'])

    def test_ct29_3_aceita_parcelamento_no_limite_exato_de_12x(self):
        self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'credito',
                'condicao_pagamento': 'parcelado',
                'parcelas': '12',
            },
        )
        self.assertEqual(Venda.objects.count(), 1)


# ==============================================================================
# CT30: Bloqueio de parcelamento acima do máximo permitido sem juros
# ==============================================================================
class CT30BloqueioParcelamentoAcimaLimiteTest(TestCase):
    def setUp(self):
        self.caixa = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(self.fornecedor, preco_venda=Decimal('600.00'), quantidade=5)
        self.client.force_login(self.caixa)
        session = self.client.session
        session['carrinho'] = [{
            'produto_id': self.produto.id,
            'nome': self.produto.nome,
            'preco': 600.00,
            'quantidade': 1,
            'subtotal': 600.00,
        }]
        session['max_parcelas_sem_juros'] = 12
        session.save()

    def test_ct30_1_bloqueia_15_parcelas_quando_limite_e_12(self):
        response = self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'credito',
                'condicao_pagamento': 'parcelado',
                'parcelas': '15',
            },
            follow=True,
        )
        self.assertEqual(Venda.objects.count(), 0)
        self.assertContains(response, 'Máximo permitido sem juros é 12x.')

    def test_ct30_2_bloqueia_parcelamento_em_forma_de_pagamento_pix(self):
        response = self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'pix',
                'condicao_pagamento': 'parcelado',
                'parcelas': '3',
            },
            follow=True,
        )
        self.assertEqual(Venda.objects.count(), 0)
        self.assertContains(response, 'O parcelamento só está disponível para Cartão de Crédito.')

    def test_ct30_3_configuracao_permite_alterar_limite_maximo_de_parcelas(self):
        self.client.post(reverse('app:caixa'), {'acao': 'config_parcelas', 'max_parcelas_sem_juros': '6'})
        self.assertEqual(self.client.session.get('max_parcelas_sem_juros'), 6)


# ==============================================================================
# CT31: Pagamento em dinheiro com valor recebido insuficiente
# ==============================================================================
class CT31PagamentoDinheiroInsuficienteTest(TestCase):
    def setUp(self):
        self.caixa = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(self.fornecedor, preco_venda=Decimal('80.00'), quantidade=10)
        self.client.force_login(self.caixa)
        session = self.client.session
        session['carrinho'] = [{
            'produto_id': self.produto.id,
            'nome': self.produto.nome,
            'preco': 80.00,
            'quantidade': 1,
            'subtotal': 80.00,
        }]
        session.save()

    def test_ct31_1_bloqueia_venda_quando_valor_recebido_menor_que_total(self):
        response = self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'dinheiro',
                'condicao_pagamento': 'avista',
                'valor_recebido': '50.00',
            },
            follow=True,
        )
        self.assertEqual(Venda.objects.count(), 0)
        self.assertContains(response, 'Valor recebido (R$ 50.00) é menor que o total da compra (R$ 80.00)!')

    def test_ct31_2_nao_abate_estoque_quando_pagamento_e_recusado(self):
        self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'dinheiro',
                'condicao_pagamento': 'avista',
                'valor_recebido': '50.00',
            },
        )
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.quantidade, 10)

    def test_ct31_3_mantem_itens_no_carrinho_apos_valor_insuficiente(self):
        self.client.post(
            reverse('app:caixa'),
            {
                'acao': 'finalizar',
                'forma_pagamento': 'dinheiro',
                'condicao_pagamento': 'avista',
                'valor_recebido': '50.00',
            },
        )
        self.assertEqual(len(self.client.session.get('carrinho', [])), 1)


# ==============================================================================
# CT32: Emissão de nota interna de retirada do pedido após venda
# ==============================================================================
class CT32NotaInternaRetiradaPedidoTest(TestCase):
    def setUp(self):
        self.caixa = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.fornecedor = criar_fornecedor_teste()
        self.p1 = criar_produto_teste(self.fornecedor, nome="Item Alfa", preco_venda=Decimal('100.00'), quantidade=10)
        self.p2 = criar_produto_teste(self.fornecedor, nome="Item Beta", preco_venda=Decimal('20.00'), quantidade=10)
        self.client.force_login(self.caixa)
        session = self.client.session
        session['carrinho'] = [
            {'produto_id': self.p1.id, 'nome': 'Item Alfa', 'preco': 100.00, 'quantidade': 1, 'subtotal': 100.00},
            {'produto_id': self.p2.id, 'nome': 'Item Beta', 'preco': 20.00, 'quantidade': 1, 'subtotal': 20.00},
        ]
        session.save()

    def test_ct32_1_gera_nota_com_dois_itens_distintos_retirados(self):
        self.client.post(reverse('app:caixa'), {'acao': 'finalizar', 'forma_pagamento': 'pix'})
        nota = self.client.session.get('nota_fiscal_venda')
        self.assertEqual(len(nota['itens']), 2)

    def test_ct32_2_nota_contem_nome_codigo_e_preco_de_cada_item(self):
        self.client.post(reverse('app:caixa'), {'acao': 'finalizar', 'forma_pagamento': 'pix'})
        nota = self.client.session.get('nota_fiscal_venda')
        self.assertEqual(nota['itens'][0]['nome'], 'Item Alfa')
        self.assertEqual(nota['itens'][0]['produto_id'], self.p1.id)
        self.assertEqual(nota['itens'][0]['preco'], 100.00)

    def test_ct32_3_total_da_nota_corresponde_a_soma_dos_itens_retirados(self):
        self.client.post(reverse('app:caixa'), {'acao': 'finalizar', 'forma_pagamento': 'pix'})
        nota = self.client.session.get('nota_fiscal_venda')
        self.assertEqual(nota['total'], 120.00)


# ==============================================================================
# CT33: Geração de espelho de nota com dados fiscais completos
# ==============================================================================
class CT33EspelhoNotaDadosFiscaisTest(TestCase):
    def setUp(self):
        self.caixa = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(self.fornecedor, nome="Cabo Flexível", preco_venda=Decimal('20.00'), quantidade=10)
        self.client.force_login(self.caixa)
        session = self.client.session
        session['carrinho'] = [{
            'produto_id': self.produto.id,
            'nome': 'Cabo Flexível',
            'preco': 20.00,
            'quantidade': 2,
            'subtotal': 40.00,
        }]
        session.save()

    def test_ct33_1_espelho_contem_dados_do_emitente_da_loja(self):
        self.client.post(reverse('app:caixa'), {'acao': 'finalizar', 'forma_pagamento': 'pix'})
        nota = self.client.session.get('nota_fiscal_venda')
        emitente = nota['emitente']
        self.assertEqual(emitente['nome_local'], 'Logaritmo Ferragens')
        self.assertEqual(emitente['razao_social'], 'Logaritmo Comercio de Ferragens Ltda')
        self.assertIn('documento', emitente)
        self.assertIn('endereco_completo', emitente)

    def test_ct33_2_contexto_do_caixa_disponibiliza_nota_fiscal_para_renderizacao(self):
        self.client.post(reverse('app:caixa'), {'acao': 'finalizar', 'forma_pagamento': 'pix'})
        response = self.client.get(reverse('app:caixa'))
        self.assertIsNotNone(response.context['nota_fiscal_venda'])
        self.assertEqual(response.context['nota_fiscal_venda']['total'], 40.00)

    def test_ct33_3_espelho_de_nota_e_consumido_da_sessao_apos_exibicao(self):
        self.client.post(reverse('app:caixa'), {'acao': 'finalizar', 'forma_pagamento': 'pix'})
        self.client.get(reverse('app:caixa'))
        self.assertIsNone(self.client.session.get('nota_fiscal_venda'))


# ==============================================================================
# CT34: Relatório de fechamento do caixa do dia anterior (com e sem vendas)
# ==============================================================================
class CT34RelatorioFechamentoCaixaTest(TestCase):
    def setUp(self):
        self.caixa = criar_usuario_teste(email='caixa@logaritmo.com', role='CAIXA')
        self.client.force_login(self.caixa)
        self.v_dinheiro = Venda.objects.create(valor_total=Decimal('150.00'), forma_pagamento='Dinheiro')
        self.v_pix = Venda.objects.create(valor_total=Decimal('350.00'), forma_pagamento='PIX')
        self.v_ontem = Venda.objects.create(valor_total=Decimal('760.00'), forma_pagamento='Dinheiro')

        Venda.objects.filter(id__in=[self.v_dinheiro.id, self.v_pix.id]).update(data_venda=timezone.now())
        Venda.objects.filter(id=self.v_ontem.id).update(data_venda=timezone.now() - timedelta(days=1))

    def test_ct34_1_relatorio_caixa_separa_totais_dinheiro_e_cartao_pix_do_dia(self):
        response = self.client.get(reverse('app:relatorio'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_dinheiro'], 150.00)
        self.assertEqual(response.context['total_cartao_pix'], 350.00)
        self.assertEqual(response.context['total_geral'], 500.00)

    def test_ct34_2_consulta_dia_anterior_retorna_total_vendido_correto(self):
        ontem_str = (timezone.now().date() - timedelta(days=1)).strftime('%Y-%m-%d')
        hoje_str = timezone.now().date().strftime('%Y-%m-%d')
        response = self.client.get(reverse('app:relatorio'), {'data_1': ontem_str, 'data_2': hoje_str})
        self.assertEqual(response.context['total_dia_1'], 760.00)
        self.assertEqual(response.context['total_dia_2'], 500.00)

    def test_ct34_3_dia_sem_vendas_retorna_zero_sem_erro(self):
        response = self.client.get(reverse('app:relatorio'), {'data_1': '2020-01-01', 'data_2': '2020-01-02'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['total_dia_1'], 0.0)
        self.assertEqual(response.context['total_dia_2'], 0.0)


# ==============================================================================
# CT35: Relatório de pedido de compra (quantidade, custos e prazo de entrega)
# ==============================================================================
class CT35RelatorioPedidoCompraTest(TestCase):
    def setUp(self):
        self.compras = criar_usuario_teste(email='compras@logaritmo.com', role='COMPRAS')
        self.fornecedor = criar_fornecedor_teste(nome="Atacadão Ferragens", cnpj="11222333000181")
        self.produto = criar_produto_teste(self.fornecedor, nome="Furadeira 650W", preco_custo=Decimal('100.00'))
        self.client.force_login(self.compras)

    def test_ct35_1_registra_pedido_compra_com_quantidade_custo_e_prazo(self):
        response = self.client.post(
            reverse('app:painel'),
            {
                'data_agendamento': '01/12/2026',
                'horario': '14:00',
                'fornecedor_id': self.fornecedor.id,
                'produto_id': self.produto.id,
                'quantidade_solicitada': '5',
                'custo_unitario': '100.00',
                'prazo_entrega': '2026-12-07',
                'observacoes': 'Pedido reposição',
            },
        )
        self.assertEqual(response.status_code, 302)
        pedido = AgendamentoPedido.objects.first()
        self.assertEqual(pedido.quantidade_solicitada, 5)
        self.assertEqual(pedido.custo_total, Decimal('500.00'))
        self.assertEqual(pedido.prazo_entrega, date(2026, 12, 7))

    def test_ct35_2_relatorio_exibe_totalizadores_de_quantidade_e_custo(self):
        AgendamentoPedido.objects.create(
            fornecedor=self.fornecedor,
            produto=self.produto,
            quantidade_solicitada=4,
            custo_unitario=Decimal('100.00'),
            prazo_entrega=date(2026, 12, 7),
            data_agendamento=date(2026, 12, 1),
            horario=time(10, 0),
        )
        response = self.client.get(reverse('app:painel'))
        self.assertEqual(response.context['total_produtos_solicitados'], 4)
        self.assertEqual(response.context['custo_total_pedidos'], Decimal('400.00'))
        self.assertContains(response, '07/12/2026')

    def test_ct35_3_rejeita_quantidade_solicitada_invalida_menor_que_1(self):
        response = self.client.post(
            reverse('app:painel'),
            {
                'data_agendamento': '01/12/2026',
                'horario': '14:00',
                'fornecedor_id': self.fornecedor.id,
                'quantidade_solicitada': '0',
                'custo_unitario': '100.00',
            },
            follow=True,
        )
        self.assertEqual(AgendamentoPedido.objects.count(), 0)
        self.assertContains(response, 'Dados inválidos no pedido')


# ==============================================================================
# CT36: Comparação de pedido recebido com nota fiscal sem divergência
# ==============================================================================
class CT36ComparacaoPedidoSemDivergenciaTest(TestCase):
    def setUp(self):
        self.fornecedor = criar_fornecedor_teste()
        self.produto = criar_produto_teste(self.fornecedor, nome="Argamassa 20kg", preco_custo=Decimal('71.00'), quantidade=0)
        self.pedido = AgendamentoPedido.objects.create(
            fornecedor=self.fornecedor,
            produto=self.produto,
            quantidade_solicitada=20,
            custo_unitario=Decimal('71.00'),
            prazo_entrega=date(2026, 12, 5),
            data_agendamento=date(2026, 11, 30),
            horario=time(9, 30),
        )

    def test_ct36_1_quantidade_e_custo_unitario_conferem_sem_divergencia(self):
        qtd_nota = 20
        custo_nota = Decimal('71.00')
        self.assertEqual(self.pedido.quantidade_solicitada, qtd_nota)
        self.assertEqual(self.pedido.custo_unitario, custo_nota)

    def test_ct36_2_custo_total_do_pedido_bate_com_valor_total_da_nota_1420(self):
        valor_nota = Decimal('1420.00')
        self.assertEqual(self.pedido.custo_total, valor_nota)

    def test_ct36_3_identifica_divergencia_quando_quantidade_recebida_difere(self):
        qtd_recebida_divergente = 18
        divergencia = self.pedido.quantidade_solicitada - qtd_recebida_divergente
        self.assertEqual(divergencia, 2)


# ==============================================================================
# CT37: Entrada de itens no estoque após conferência da nota fiscal
# ==============================================================================
class CT37EntradaItensEstoqueTest(TestCase):
    def setUp(self):
        self.compras = criar_usuario_teste(email='compras@logaritmo.com', role='COMPRAS')
        self.estoque = criar_usuario_teste(email='estoque@logaritmo.com', role='ESTOQUE')
        self.fornecedor = criar_fornecedor_teste()

    def test_ct37_1_registra_entrada_de_novo_item_no_banco_de_dados(self):
        self.client.force_login(self.compras)
        response = self.client.post(
            reverse('app:painel'),
            {
                'nome_produto': 'Argamassa AC-III',
                'fornecedor_id': self.fornecedor.id,
                'categoria': 'Construção',
                'codigo_barras': '7893332221110',
                'preco_custo': '32.00',
                'quantidade': '20',
                'estoque_maximo': '100',
            },
            follow=True,
        )
        self.assertContains(response, 'Produto adicionado ao estoque com sucesso!')
        produto = Produto.objects.get(codigo_barras='7893332221110')
        self.assertEqual(produto.quantidade, 20)

    def test_ct37_2_item_cadastrado_fica_disponivel_na_consulta_de_estoque(self):
        produto = criar_produto_teste(self.fornecedor, nome="Argamassa AC-III", codigo_barras="7893332221110", quantidade=20)
        self.client.force_login(self.estoque)
        response = self.client.get(reverse('app:item'), {'codigo_barras': '7893332221110'})
        self.assertEqual(response.context['produto'], produto)

    def test_ct37_3_item_cadastrado_fica_disponivel_para_emissao_de_etiquetas(self):
        produto = criar_produto_teste(self.fornecedor, nome="Argamassa AC-III", codigo_barras="7893332221110", quantidade=20)
        self.client.force_login(self.estoque)
        response = self.client.get(reverse('app:etiquetas'), {'produto_id': produto.id})
        self.assertEqual(response.context['produto'], produto)


# ==============================================================================
# CT38: Encerramento imediato de sessão ao realizar logout
# ==============================================================================
class CT38EncerramentoSessaoLogoutTest(TestCase):
    def setUp(self):
        self.user = criar_usuario_teste(email='admin@logaritmo.com', role='ADMINISTRADOR')
        self.client.force_login(self.user)

    def test_ct38_1_logout_encerra_sessao_e_redireciona_para_login(self):
        response = self.client.get(reverse('app:logout'))
        self.assertRedirects(response, reverse('app:index'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_ct38_2_tentar_acessar_dashboard_apos_logout_bloqueia_acesso(self):
        self.client.get(reverse('app:logout'))
        response = self.client.get(reverse('app:dashboard'))
        self.assertEqual(response.status_code, 302)

    def test_ct38_3_logout_limpa_dados_temporarios_de_carrinho_da_sessao(self):
        session = self.client.session
        session['carrinho'] = [{'produto_id': 1, 'nome': 'Teste', 'preco': 10.0, 'quantidade': 1, 'subtotal': 10.0}]
        session.save()

        self.client.get(reverse('app:logout'))
        self.assertNotIn('carrinho', self.client.session)
