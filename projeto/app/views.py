from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout, get_user_model
from functools import wraps
from django.db.models import Sum, F, Q
from django.utils import timezone
from datetime import datetime
from decimal import Decimal, InvalidOperation

from .forms import (
    UsuarioCadastroForm, FornecedorCadastro, ProdutoCadastro,
    TributacaoImpostosForm, FinalizarVendaForm, RelatorioVendasForm
)
from .models import Fornecedor, Produto, Categoria, Cliente, Venda, ItemVenda, AgendamentoPedido

Usuario = get_user_model()


def rota_inicial_usuario(user):
    if not user or not user.is_authenticated:
        return 'app:index'
    role = getattr(user, 'role', '')
    if role == 'ADMINISTRADOR' or getattr(user, 'is_superuser', False):
        return 'app:dashboard'
    if role == 'ESTOQUE':
        return 'app:controle'
    if role in ('VENDEDOR', 'VENDAS'):
        return 'app:nova'
    if role == 'CAIXA':
        return 'app:caixa'
    if role == 'COMPRAS':
        return 'app:painel'
    return 'app:index'


def permissao_requerida(teste_func, mensagem="Você não tem permissão para acessar esta página.", redirecionar_para=None):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.error(request, "Faça login para acessar esta página.")
                return redirect("app:index")

            if not teste_func(request.user):
                messages.error(request, mensagem)
                destino = redirecionar_para or rota_inicial_usuario(request.user)
                return redirect(destino)

            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator


def acesso_estoque(user):
    return user.is_authenticated and (user.role == 'ESTOQUE' or user.role == 'ADMINISTRADOR')


def acesso_vendas(user):
    return user.is_authenticated and (user.role == 'VENDEDOR' or user.role == 'ADMINISTRADOR')


def acesso_caixa(user):
    return user.is_authenticated and (user.role == 'CAIXA' or user.role == 'ADMINISTRADOR')


def acesso_compras(user):
    return user.is_authenticated and (user.role == 'COMPRAS' or user.role == 'ADMINISTRADOR')


def login_view(request):
    if request.user.is_authenticated:
        return redirect(rota_inicial_usuario(request.user))

    if request.method == 'POST':
        email = request.POST.get('email')
        senha = request.POST.get('senha')

        user = authenticate(request, username=email, password=senha)

        if user is not None:
            login(request, user)
            return redirect(rota_inicial_usuario(user))
        else:
            messages.error(request, 'E-mail ou senha inválidos.')

    return render(request, 'index.html')


def logout_view(request):
    for chave in ('carrinho', 'ultimo_item_nome', 'ultimo_item_preco', 'nota_fiscal_venda', 'ultima_venda'):
        request.session.pop(chave, None)
    logout(request)
    messages.info(request, 'Sessão encerrada.')
    return redirect('app:index')


def cadastro_view(request):
    if request.method == 'POST':
        form = UsuarioCadastroForm(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, 'Funcionário cadastrado com sucesso!')
            return redirect('app:login')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"Erro no campo '{field}': {error}")
    else:
        form = UsuarioCadastroForm()

    return render(request, 'cadastro.html', {'form': form})


def cadastro_fornecedor_view(request):
    if request.method == 'POST':
        form = FornecedorCadastro(request.POST)

        if form.is_valid():
            form.save()
            messages.success(request, 'Fornecedor cadastrado com sucesso!')
            return redirect('app:painel')
        else:
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, f"Erro no campo '{field}': {error}")
            return redirect('app:painel')
    else:
        return redirect('app:painel')


def listar_usuarios_view(request):
    return render(request, 'listar.html')


def editar_usuario_view(request, id=None):
    return render(request, 'editar.html')


def deletar_usuario_view(request, id=None):
    return render(request, 'confirmar_delecao.html')


def acesso_admin(user):
    return user.is_authenticated and (getattr(user, 'role', '') == 'ADMINISTRADOR' or getattr(user, 'is_superuser', False))


@permissao_requerida(acesso_admin, "Acesso restrito ao painel administrativo.")
def dashboard_admin_view(request):
    if request.method == 'POST' and 'novo_orcamento' in request.POST:
        try:
            novo_orcamento = float(request.POST.get('novo_orcamento', 0))
            if novo_orcamento < 0:
                messages.error(request, 'O orçamento mensal não pode ser negativo.')
                return redirect('app:dashboard')
            request.session['orcamento_mensal'] = novo_orcamento
            messages.success(request, 'Orçamento mensal atualizado com sucesso!')
        except ValueError:
            messages.error(request, 'Valor inválido para o orçamento.')
        return redirect('app:dashboard')

    orcamento_definido = request.session.get('orcamento_mensal', 10000.00)
    LIMITE_ESTOQUE_BAIXO = 10
    produtos_para_comprar = Produto.objects.filter(quantidade__lte=LIMITE_ESTOQUE_BAIXO).order_by('quantidade')

    ESTOQUE_DESEJADO = 20
    total_necessidade_compra = sum(
        (ESTOQUE_DESEJADO - p.quantidade) * float(p.preco_custo or 0)
        for p in produtos_para_comprar if p.quantidade < ESTOQUE_DESEJADO
    )

    saldo_disponivel = orcamento_definido - total_necessidade_compra

    context = {
        'orcamento_definido': orcamento_definido,
        'total_gasto': total_necessidade_compra,
        'saldo_disponivel': saldo_disponivel,
        'produtos_necessidade': produtos_para_comprar,
        'nome_usuario': request.user.first_name or request.user.username,
    }
    return render(request, 'dashboard_admin.html', context)


@permissao_requerida(acesso_estoque, "Acesso restrito ao setor de Estoque.")
def controle_estoque_view(request):
    if request.method == 'POST' and 'novo_estoque_maximo' in request.POST:
        produto_id = request.POST.get('produto_id')
        produto = get_object_or_404(Produto, id=produto_id)
        try:
            novo_max = int(request.POST.get('novo_estoque_maximo', 0))
            if novo_max < 0:
                messages.error(request, 'O estoque máximo não pode ser negativo.')
            else:
                produto.estoque_maximo = novo_max
                produto.save()
                messages.success(
                    request,
                    f'Estoque máximo de "{produto.nome}" definido para {novo_max} UN.'
                )
        except (ValueError, TypeError):
            messages.error(request, 'Valor inválido para o estoque máximo.')
        return redirect('app:controle')

    busca = request.GET.get('busca', '').strip()

    if busca:
        produtos = Produto.objects.filter(
            Q(nome__icontains=busca) | Q(codigo_barras__icontains=busca) | Q(id__icontains=busca)
        ).order_by('-id')
    else:
        produtos = Produto.objects.all().order_by('-id')

    produtos_sobrecarga = [
        p for p in Produto.objects.all()
        if getattr(p, 'estoque_maximo', None) is not None and p.quantidade > p.estoque_maximo
    ]

    total_tipos = Produto.objects.count()
    total_itens_fisicos = Produto.objects.aggregate(total=Sum('quantidade'))['total'] or 0
    valor_total_estoque = Produto.objects.aggregate(
        total=Sum(F('preco_custo') * F('quantidade'))
    )['total'] or 0.0

    context = {
        'produtos': produtos,
        'produtos_sobrecarga': produtos_sobrecarga,
        'busca': busca,
        'total_tipos': total_tipos,
        'total_itens_fisicos': total_itens_fisicos,
        'valor_total_estoque': valor_total_estoque,
        'nome_usuario': request.user.first_name or request.user.username,
    }
    return render(request, 'estoque_controle.html', context)

@permissao_requerida(acesso_estoque, "Acesso restrito ao setor de Estoque.")
def deletar_produto_view(request, produto_id):
    if request.method == 'POST':
        produto = get_object_or_404(Produto, id=produto_id)
        nome_produto = produto.nome
        produto.delete()
        messages.success(request, f'Produto "{nome_produto}" removido com sucesso!')
    return redirect('app:controle')


@permissao_requerida(acesso_estoque, "Acesso restrito ao setor de Estoque.")
def consultar_item_view(request, produto_id=None):
    produto = None
    codigo_interno = request.GET.get('codigo_interno', '').strip()
    codigo_barras = request.GET.get('codigo_barras', '').strip()

    if produto_id:
        produto = get_object_or_404(Produto, id=produto_id)
    elif codigo_interno:
        busca_id = codigo_interno.replace('#', '')
        if busca_id.isdigit():
            produto = Produto.objects.filter(id=busca_id).first()
    elif codigo_barras:
        produto = Produto.objects.filter(codigo_barras=codigo_barras).first()

    context = {
        'produto': produto,
        'codigo_interno_digitado': codigo_interno,
        'codigo_barras_digitado': codigo_barras,
        'nome_usuario': request.user.first_name or request.user.username,
    }
    return render(request, 'estoque_item.html', context)


@permissao_requerida(acesso_estoque, "Acesso restrito ao setor de Estoque.")
def consultar_estoque(request):
    produtos = list(Produto.objects.select_related("fornecedor").all())

    for produto in produtos:
        produto.sobrecarga = (
            produto.estoque_maximo is not None
            and produto.quantidade > produto.estoque_maximo
        )

    return render(request, "estoque/consulta_estoque.html", {
        "produtos": produtos,
    })


@permissao_requerida(acesso_estoque, "Acesso restrito ao setor de Estoque.")
def detalhes_item_view(request, produto_id=None):
    return consultar_item_view(request, produto_id=produto_id)


@permissao_requerida(acesso_estoque, "Acesso restrito ao setor de Estoque.")
def etiquetas_view(request):
    return redirect('app:gerar_etiquetas')


@permissao_requerida(acesso_estoque, "Acesso restrito ao setor de Estoque.")
def gerar_etiquetas_view(request):
    todos_produtos = Produto.objects.all().order_by('-id')

    produto = None
    produto_id = request.GET.get('produto_id') or request.POST.get('produto_id')
    busca = request.GET.get('busca_etiqueta', '').strip()

    qtd_raw = request.POST.get('qtd_etiquetas', '1').strip() if request.method == 'POST' else '1'
    try:
        qtd_etiquetas = int(qtd_raw)
        if qtd_etiquetas < 1:
            qtd_etiquetas = 1
    except (ValueError, TypeError):
        qtd_etiquetas = 1

    if busca:
        if busca.isdigit():
            todos_produtos = Produto.objects.filter(
                Q(id=busca) | Q(codigo_barras=busca) | Q(nome__icontains=busca)
            ).order_by('-id')
        else:
            todos_produtos = Produto.objects.filter(
                Q(nome__icontains=busca) | Q(codigo_barras__icontains=busca)
            ).order_by('-id')

    if produto_id:
        produto = Produto.objects.filter(id=produto_id).first()
    elif todos_produtos.exists():
        produto = todos_produtos.first()

    imprimir = bool(request.method == 'POST' and 'imprimir' in request.POST)

    context = {
        'todos_produtos': todos_produtos,
        'produto': produto,
        'busca': busca,
        'qtd_etiquetas': qtd_etiquetas,
        'imprimir': imprimir,
        'nome_usuario': request.user.first_name or request.user.username,
    }
    return render(request, 'estoque_etiquetas.html', context)


@permissao_requerida(acesso_vendas, "Acesso restrito aos Vendedores.")
def nova_venda_view(request):
    if request.method == 'POST':
        itens_raw = request.POST.getlist('produtos_carrinho')
        metodo_pagamento = request.POST.get('metodo_pagamento', '').strip()

        if not itens_raw:
            messages.error(request, 'Adicione ao menos um item ao carrinho antes de finalizar.')
            return redirect('app:nova')

        if not metodo_pagamento:
            messages.error(request, 'Selecione a forma de pagamento.')
            return redirect('app:nova')

        itens_validados = []
        total_venda = Decimal('0.00')

        for entrada in itens_raw:
            partes = entrada.split('|')
            if len(partes) < 2:
                continue
            try:
                prod_id = int(partes[0])
                qtd = int(partes[1])
            except ValueError:
                continue

            if qtd <= 0:
                continue

            produto_obj = Produto.objects.filter(id=prod_id).first()
            if not produto_obj:
                messages.error(request, f'Produto #{prod_id} não encontrado.')
                return redirect('app:nova')

            if produto_obj.quantidade < qtd:
                messages.error(
                    request,
                    f'Estoque insuficiente para "{produto_obj.nome}". Disponível: {produto_obj.quantidade} un.'
                )
                return redirect('app:nova')

            preco_unit = Decimal(str(produto_obj.preco_venda or produto_obj.preco_custo or 0))
            subtotal = preco_unit * qtd
            total_venda += subtotal
            itens_validados.append({
                'produto': produto_obj,
                'quantidade': qtd,
                'preco_unit': preco_unit,
                'subtotal': subtotal,
            })

        if not itens_validados:
            messages.error(request, 'Nenhum item válido informado na venda.')
            return redirect('app:nova')

        itens_carrinho_caixa = []
        itens_nota = []
        for item in itens_validados:
            prod = item['produto']
            qtd = item['quantidade']
            preco_unit = item['preco_unit']
            subtotal = item['subtotal']

            itens_carrinho_caixa.append({
                'produto_id': prod.id,
                'nome': prod.nome,
                'preco': float(preco_unit),
                'quantidade': qtd,
                'subtotal': float(subtotal),
            })

            itens_nota.append({
                'nome': prod.nome,
                'tipo': getattr(prod, 'categoria', None) or 'Geral',
                'codigo': prod.codigo_barras or f'#{prod.id}',
                'preco': float(preco_unit),
                'quantidade': qtd,
                'subtotal': float(subtotal),
            })

        fila_caixa = request.session.get('vendas_pendentes_caixa', [])
        numero_pedido = len(fila_caixa) + 1
        data_hora = timezone.localtime(timezone.now()).strftime('%d/%m/%Y %H:%M')
        nome_vendedor = request.user.first_name or request.user.username

        fila_caixa.append({
            'pedido_id': numero_pedido,
            'data': data_hora,
            'vendedor': nome_vendedor,
            'metodo_pagamento': metodo_pagamento.lower(),
            'total': float(total_venda),
            'itens': itens_carrinho_caixa,
        })
        request.session['vendas_pendentes_caixa'] = fila_caixa

        # Carrega também no carrinho atual do caixa para conclusão imediata
        request.session['carrinho'] = itens_carrinho_caixa
        ultimo = itens_carrinho_caixa[-1]
        request.session['ultimo_item_nome'] = ultimo['nome']
        request.session['ultimo_item_preco'] = ultimo['preco']
        request.session['venda_vendedor_pendente'] = {
            'pedido_id': numero_pedido,
            'data': data_hora,
            'vendedor': nome_vendedor,
            'metodo_pagamento': metodo_pagamento.lower(),
        }

        # RF09: Nota interna de retirada dos itens após a venda
        request.session['nota_interna_retirada'] = {
            'venda_id': f'PED-{numero_pedido}',
            'data': data_hora,
            'vendedor': nome_vendedor,
            'forma_pagamento': metodo_pagamento.upper(),
            'total': float(total_venda),
            'itens': itens_nota,
        }

        messages.success(
            request,
            f'Pedido #{numero_pedido} enviado ao Caixa para conclusão! Nota interna gerada.'
        )
        return redirect('app:nova')

    busca_produto = request.GET.get('busca_produto', '').strip()
    produto = None
    produtos_encontrados = Produto.objects.none()

    if busca_produto:
        if busca_produto.isdigit():
            qs_encontrados = Produto.objects.filter(
                Q(id=busca_produto) | Q(codigo_barras=busca_produto) | Q(nome__icontains=busca_produto)
            ).order_by('nome')
        else:
            qs_encontrados = Produto.objects.filter(
                Q(nome__icontains=busca_produto) | Q(codigo_barras__icontains=busca_produto)
            ).order_by('nome')

        produtos_encontrados = list(qs_encontrados)
        for p in produtos_encontrados:
            p.preco_exibicao = (
                p.preco_venda
                if (p.preco_venda is not None and p.preco_venda > 0)
                else (p.preco_custo or Decimal('0.00'))
            )
        produto = produtos_encontrados[0] if produtos_encontrados else None

    nota_interna = request.session.pop('nota_interna_retirada', None)

    context = {
        'produto': produto,
        'produtos_encontrados': produtos_encontrados,
        'busca_digitada': busca_produto,
        'nota_interna': nota_interna,
        'nome_usuario': request.user.first_name if request.user.is_authenticated else "Vendedor"
    }
    return render(request, 'vendas_vendedor.html', context)


@permissao_requerida(acesso_caixa, "Acesso restrito ao Caixa (PDV).")
def caixa_pdv_view(request):
    if request.method == 'GET' and request.GET.get('carregar_pedido'):
        try:
            idx_pedido = int(request.GET.get('carregar_pedido')) - 1
            fila = request.session.get('vendas_pendentes_caixa', [])
            if 0 <= idx_pedido < len(fila):
                pedido_sel = fila[idx_pedido]
                request.session['carrinho'] = pedido_sel['itens']
                if pedido_sel['itens']:
                    request.session['ultimo_item_nome'] = pedido_sel['itens'][-1]['nome']
                    request.session['ultimo_item_preco'] = pedido_sel['itens'][-1]['preco']
                request.session['venda_vendedor_pendente'] = {
                    'pedido_id': pedido_sel['pedido_id'],
                    'data': pedido_sel['data'],
                    'vendedor': pedido_sel['vendedor'],
                    'metodo_pagamento': pedido_sel['metodo_pagamento'],
                }
                messages.info(request, f"Pedido #{pedido_sel['pedido_id']} do vendedor {pedido_sel['vendedor']} carregado no Caixa.")
                return redirect('app:caixa')
        except (ValueError, TypeError):
            pass

    carrinho = request.session.get('carrinho', [])
    ultimo_item_nome = request.session.get('ultimo_item_nome', '---')
    ultimo_item_preco = request.session.get('ultimo_item_preco', 0.0)
    max_parcelas_sem_juros = int(request.session.get('max_parcelas_sem_juros', 12))
    vendas_pendentes_caixa = request.session.get('vendas_pendentes_caixa', [])
    venda_vendedor_pendente = request.session.get('venda_vendedor_pendente')

    emitente_padrao = request.session.get('emitente_nota', {
        'nome_local': 'Logaritmo Ferragens',
        'razao_social': 'Logaritmo Comercio de Ferragens Ltda',
        'documento': '00.000.000/0001-00',
        'endereco_completo': 'Rua Principal, 100 - Centro, Araras - SP, CEP 13600-000',
        'inscricao_estadual': '',
    })

    if request.method == 'POST':
        acao = request.POST.get('acao')

        if acao == 'config_parcelas':
            try:
                novo_limite = int(request.POST.get('max_parcelas_sem_juros', 12))
                if novo_limite < 1:
                    messages.error(request, 'O limite de parcelas sem juros deve ser pelo menos 1x.')
                else:
                    request.session['max_parcelas_sem_juros'] = novo_limite
                    messages.success(request, f'Limite configurado para até {novo_limite}x sem juros!')
            except (ValueError, TypeError):
                messages.error(request, 'Valor inválido para parcelas sem juros.')
            return redirect('app:caixa')

        elif acao == 'adicionar':
            codigo_barras = request.POST.get('codigo_barras', '').strip()
            if codigo_barras:
                produto = None
                if codigo_barras.isdigit():
                    produto = Produto.objects.filter(
                        Q(codigo_barras=codigo_barras) | Q(id=codigo_barras)
                    ).first()
                if not produto:
                    produto = Produto.objects.filter(nome__icontains=codigo_barras).first()

                if produto:
                    if produto.quantidade > 0:
                        preco_item = float(produto.preco_venda if produto.preco_venda else (produto.preco_custo or 0))

                        item_existente = next((item for item in carrinho if item['produto_id'] == produto.id), None)
                        if item_existente:
                            item_existente['quantidade'] += 1
                            item_existente['subtotal'] = item_existente['quantidade'] * preco_item
                        else:
                            carrinho.append({
                                'produto_id': produto.id,
                                'nome': produto.nome,
                                'preco': preco_item,
                                'quantidade': 1,
                                'subtotal': preco_item
                            })

                        request.session['carrinho'] = carrinho
                        request.session['ultimo_item_nome'] = produto.nome
                        request.session['ultimo_item_preco'] = preco_item
                        messages.success(request, f'Item "{produto.nome}" adicionado!')
                    else:
                        messages.error(request, f'Produto "{produto.nome}" está sem estoque!')
                else:
                    messages.error(request, 'Produto não encontrado.')

            return redirect('app:caixa')

        elif acao == 'limpar':
            request.session['carrinho'] = []
            request.session['ultimo_item_nome'] = '---'
            request.session['ultimo_item_preco'] = 0.0
            messages.info(request, 'Carrinho esvaziado.')
            return redirect('app:caixa')

        elif acao == 'finalizar':
            forma_pagamento = request.POST.get('forma_pagamento', '').strip()
            condicao_pagamento = request.POST.get('condicao_pagamento', 'avista').strip()
            valor_recebido = request.POST.get('valor_recebido')
            total_compra = float(sum(item['subtotal'] for item in carrinho))

            try:
                qtd_parcelas = int(request.POST.get('parcelas', 1))
            except (ValueError, TypeError):
                qtd_parcelas = 1

            if not carrinho:
                messages.error(request, 'Não há itens na venda atual!')
                return redirect('app:caixa')

            if not forma_pagamento:
                messages.error(request, 'Selecione uma forma de pagamento.')
                return redirect('app:caixa')

            if condicao_pagamento != 'parcelado':
                condicao_pagamento = 'avista'
                qtd_parcelas = 1
            else:
                if qtd_parcelas < 2:
                    messages.error(request, 'Para pagamento parcelado, informe ao menos 2 parcelas.')
                    return redirect('app:caixa')
                if forma_pagamento != 'credito':
                    messages.error(request, 'O parcelamento só está disponível para Cartão de Crédito.')
                    return redirect('app:caixa')
                if qtd_parcelas > max_parcelas_sem_juros:
                    messages.error(
                        request,
                        f'Máximo permitido sem juros é {max_parcelas_sem_juros}x. Ajuste o número de parcelas ou o limite.'
                    )
                    return redirect('app:caixa')

            valor_recebido_float = 0.0
            if valor_recebido:
                try:
                    valor_recebido_float = float(valor_recebido)
                    if condicao_pagamento == 'avista' and forma_pagamento == 'dinheiro' and valor_recebido_float < total_compra:
                        messages.error(
                            request,
                            f'Valor recebido (R$ {valor_recebido_float:.2f}) é menor que o total da compra (R$ {total_compra:.2f})!'
                        )
                        return redirect('app:caixa')
                except ValueError:
                    messages.error(request, 'Valor recebido inválido.')
                    return redirect('app:caixa')

            try:
                form = FinalizarVendaForm(request.POST)
                if form.is_valid():
                    venda = form.efetivar_venda(request, carrinho, total_compra)
                    troco = (
                        (valor_recebido_float - total_compra)
                        if (condicao_pagamento == 'avista' and forma_pagamento == 'dinheiro' and valor_recebido_float > total_compra)
                        else 0.0
                    )
                    valor_parcela = round(total_compra / qtd_parcelas, 2)
                    sem_juros = (condicao_pagamento == 'parcelado' and qtd_parcelas <= max_parcelas_sem_juros)

                    request.session['nota_fiscal_venda'] = {
                        'id': venda.id,
                        'data': timezone.localtime(timezone.now()).strftime('%d/%m/%Y %H:%M'),
                        'forma_pagamento': forma_pagamento,
                        'condicao_pagamento': condicao_pagamento,
                        'condicao_label': 'Parcelado' if condicao_pagamento == 'parcelado' else 'À vista',
                        'parcelas': qtd_parcelas,
                        'valor_parcela': float(valor_parcela),
                        'sem_juros': sem_juros,
                        'itens': carrinho,
                        'total': float(total_compra),
                        'valor_recebido': float(valor_recebido_float),
                        'troco': float(troco),
                        'emitente': emitente_padrao,
                    }

                    pedido_atual = request.session.pop('venda_vendedor_pendente', None)
                    if pedido_atual and 'vendas_pendentes_caixa' in request.session:
                        request.session['vendas_pendentes_caixa'] = [
                            p for p in request.session['vendas_pendentes_caixa']
                            if p.get('pedido_id') != pedido_atual.get('pedido_id')
                        ]
                    request.session['carrinho'] = []
                    request.session['ultimo_item_nome'] = '---'
                    request.session['ultimo_item_preco'] = 0.0

                    info_parcela = (
                        f" (Parcelado - {qtd_parcelas}x de R$ {valor_parcela:.2f}{' sem juros' if sem_juros else ''})"
                        if condicao_pagamento == 'parcelado'
                        else " (À vista)"
                    )

                    if troco > 0:
                        messages.success(request, f'Venda #{venda.id} finalizada{info_parcela}! Troco: R$ {troco:.2f}')
                    else:
                        messages.success(request, f'Venda #{venda.id} finalizada{info_parcela}!')
                else:
                    for field, errors in form.errors.items():
                        for error in errors:
                            messages.error(request, f"Erro no campo '{field}': {error}")
            except Exception as e:
                messages.error(request, f'Erro ao registrar a venda: {str(e)}')

            return redirect('app:caixa')

    total_compra = float(sum(item['subtotal'] for item in carrinho))
    nota_fiscal_venda = request.session.pop('nota_fiscal_venda', None)

    context = {
        'carrinho': carrinho,
        'total_compra': total_compra,
        'ultimo_item_nome': ultimo_item_nome,
        'ultimo_item_preco': ultimo_item_preco,
        'nota_fiscal_venda': nota_fiscal_venda,
        'max_parcelas_sem_juros': max_parcelas_sem_juros,
        'vendas_pendentes_caixa': vendas_pendentes_caixa,
        'venda_vendedor_pendente': venda_vendedor_pendente,
        'nome_usuario': request.user.first_name or request.user.username,
    }
    return render(request, 'vendas_caixa.html', context)


@permissao_requerida(acesso_caixa, "Acesso restrito aos relatórios do Caixa.")
def relatorio_vendas_view(request):
    if request.method == 'POST':
        messages.success(request, 'Turno do caixa encerrado e relatório gerado com sucesso!')
        return redirect('app:relatorio')

    hoje = timezone.now().date()
    vendas_hoje = Venda.objects.filter(data_venda__date=hoje).order_by('-data_venda') if hasattr(Venda, 'data_venda') else Venda.objects.all().order_by('-id')

    total_dinheiro = 0.0
    total_cartao_pix = 0.0

    for venda in vendas_hoje:
        valor = float(venda.valor_total or 0)
        forma = str(getattr(venda, 'forma_pagamento', '') or '').lower()
        if 'dinheiro' in forma:
            total_dinheiro += valor
        else:
            total_cartao_pix += valor

    total_geral = total_dinheiro + total_cartao_pix

    form_relatorio = RelatorioVendasForm(request.GET)
    if form_relatorio.is_valid():
        data_1_str, data_2_str, total_dia_1, total_dia_2, diferenca_valor, percentual_crescimento = form_relatorio.processar_relatorio()
    else:
        data_1_str, data_2_str, total_dia_1, total_dia_2, diferenca_valor, percentual_crescimento = ('', '', 0.0, 0.0, 0.0, 0.0)

    context = {
        'vendas': vendas_hoje,
        'total_dinheiro': total_dinheiro,
        'total_cartao_pix': total_cartao_pix,
        'total_geral': total_geral,
        'data_1': data_1_str,
        'data_2': data_2_str,
        'total_dia_1': total_dia_1,
        'total_dia_2': total_dia_2,
        'diferenca_valor': diferenca_valor,
        'percentual_crescimento': percentual_crescimento,
        'nome_usuario': request.user.first_name or request.user.username,
    }
    return render(request, 'caixa_relatorio.html', context)


@permissao_requerida(acesso_compras, "Acesso restrito ao setor de Compras.")
def painel_compras_view(request):
    if request.method == 'POST':
        if 'nome_produto' in request.POST:
            estoque_max_raw = request.POST.get('estoque_maximo', '').strip()
            estoque_maximo_val = None
            if estoque_max_raw != '':
                try:
                    estoque_maximo_val = int(estoque_max_raw)
                    if estoque_maximo_val < 0:
                        messages.error(request, 'O estoque máximo não pode ser negativo.')
                        return redirect('app:painel')
                except ValueError:
                    messages.error(request, 'Valor inválido para o estoque máximo.')
                    return redirect('app:painel')

            dados_produto = {
                'nome': request.POST.get('nome_produto'),
                'fornecedor': request.POST.get('fornecedor_id'),
                'categoria': request.POST.get('categoria'),
                'codigo_barras': request.POST.get('codigo_barras'),
                'preco_custo': request.POST.get('preco_custo'),
                'quantidade': request.POST.get('quantidade'),
                'estoque_maximo': estoque_maximo_val,
            }
            form_produto = ProdutoCadastro(dados_produto, request.FILES)
            if form_produto.is_valid():
                form_produto.save()
                messages.success(request, 'Produto adicionado ao estoque com sucesso!')
            else:
                for field, errors in form_produto.errors.items():
                    for error in errors:
                        messages.error(request, f"Erro no campo '{field}': {error}")
            return redirect('app:painel')

        elif 'nome' in request.POST:
            form_fornecedor = FornecedorCadastro(request.POST)
            if form_fornecedor.is_valid():
                form_fornecedor.save()
                messages.success(request, 'Fornecedor cadastrado com sucesso!')
            else:
                for field, errors in form_fornecedor.errors.items():
                    for error in errors:
                        messages.error(request, f"Erro no campo '{field}': {error}")
            return redirect('app:painel')

        elif 'produto_id' in request.POST and 'calc_markup' in request.POST:
            try:
                produto_id = request.POST.get('produto_id')
                produto = get_object_or_404(Produto, id=produto_id)

                form = TributacaoImpostosForm(request.POST)
                if form.is_valid():
                    produto = form.processar_calculo(produto)
                    messages.success(
                        request,
                        f'Preço do produto "{produto.nome}" atualizado com sucesso para R$ {produto.preco_venda:.2f}!'
                    )
                else:
                    for field, errors in form.errors.items():
                        for error in errors:
                            messages.error(request, f"Erro no campo '{field}': {error}")
            except Exception as e:
                messages.error(request, f'Erro ao atualizar preço: {str(e)}')
            return redirect('app:painel')

        elif 'data_agendamento' in request.POST:
            try:
                data_str = request.POST.get('data_agendamento', '').strip()
                fornecedor_id = request.POST.get('fornecedor_id')
                produto_id = request.POST.get('produto_id')
                horario_str = request.POST.get('horario', '').strip()
                observacoes = request.POST.get('observacoes', '').strip()
                prazo_str = request.POST.get('prazo_entrega', '').strip()

                qtd_solicitada = int(request.POST.get('quantidade_solicitada', '1') or 1)
                if qtd_solicitada < 1:
                    raise ValueError("A quantidade solicitada deve ser pelo menos 1.")

                custo_raw = (request.POST.get('custo_unitario', '0') or '0').replace(',', '.')
                custo_unit = Decimal(custo_raw)
                if custo_unit < 0:
                    raise ValueError("O custo unitário não pode ser negativo.")

                data_formatada = datetime.strptime(data_str, '%d/%m/%Y').date()
                fornecedor = get_object_or_404(Fornecedor, id=fornecedor_id)
                produto = Produto.objects.filter(id=produto_id).first() if produto_id else None
                prazo_formatado = datetime.strptime(prazo_str, '%Y-%m-%d').date() if prazo_str else data_formatada

                AgendamentoPedido.objects.create(
                    fornecedor=fornecedor,
                    produto=produto,
                    quantidade_solicitada=qtd_solicitada,
                    custo_unitario=custo_unit,
                    prazo_entrega=prazo_formatado,
                    data_agendamento=data_formatada,
                    horario=horario_str,
                    observacoes=observacoes
                )
                messages.success(
                    request,
                    f'Pedido com "{fornecedor.nome}" registrado para {data_str} às {horario_str}!'
                )
            except (ValueError, InvalidOperation) as e:
                messages.error(request, f'Dados inválidos no pedido: {str(e)}')
            except Exception as e:
                messages.error(request, f'Erro ao agendar pedido: {str(e)}')
            return redirect('app:painel')

    lista_de_fornecedores = Fornecedor.objects.all().order_by('nome')
    lista_de_produtos = Produto.objects.all().order_by('nome')
    pedidos_relatorio = list(AgendamentoPedido.objects.select_related('fornecedor', 'produto').all())
    total_produtos_solicitados = sum(p.quantidade_solicitada for p in pedidos_relatorio)
    custo_total_pedidos = sum((p.custo_total for p in pedidos_relatorio), Decimal('0.00'))

    context = {
        'fornecedores': lista_de_fornecedores,
        'produtos': lista_de_produtos,
        'agendamentos': pedidos_relatorio,
        'total_produtos_solicitados': total_produtos_solicitados,
        'custo_total_pedidos': custo_total_pedidos,
        'nome_usuario': request.user.first_name or request.user.username,
    }
    return render(request, 'compras.html', context)