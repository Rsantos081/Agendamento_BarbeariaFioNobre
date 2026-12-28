/* Painel do barbeiro: visão mensal, notificação de pendentes, confirmar/recusar. */
const INTERVALO_VERIFICACAO_MS = 20000;
const $ = (id) => document.getElementById(id);

const estado = {
  mes: new Date(new Date().getFullYear(), new Date().getMonth(), 1),
  filtro: "todos",
  dias: [],
  idsConhecidos: null,  // Set com ids já vistos (para marcar "NOVO")
  idsNovos: new Set(),
  ultimoTotalPendentes: null,
  ultimoIdPedido: null, // maior nº de pedido já visto (para avisar de pedido novo)
};

const ROTULO_STATUS = { pendente: "Pendente", confirmado: "Confirmado", cancelado: "Cancelado", expirado: "Expirado" };

/* ===================== Autenticação ===================== */
function tratarErro(e) {
  if (e.status === 401) {
    window.location.href = "login.html";
    return;
  }
  $("alerta").replaceChildren(el("div", { class: "alerta alerta-erro" }, e.message));
}

async function iniciar() {
  try {
    const admin = await api("/api/admin/me");
    $("usuario-logado").textContent = `Olá, ${admin.usuario}`;
  } catch (e) {
    return tratarErro(e);
  }
  await carregarMes();
  setInterval(verificarPendentes, INTERVALO_VERIFICACAO_MS);
}

async function sair() {
  await api("/api/admin/logout", { metodo: "POST" }).catch(() => {});
  window.location.href = "login.html";
}

/* ===================== Carregamento do mês ===================== */
function mesTexto() {
  const m = estado.mes;
  return `${m.getFullYear()}-${String(m.getMonth() + 1).padStart(2, "0")}`;
}

async function carregarMes() {
  $("titulo-mes").textContent = estado.mes.toLocaleDateString("pt-BR", { month: "long", year: "numeric" });
  try {
    const resp = await api(`/api/admin/agendamentos?mes=${mesTexto()}`);
    $("alerta").replaceChildren();
    estado.dias = resp.dias;
    marcarNovos(resp.dias);
    estado.ultimoIdPedido = resp.ultimo_id;
    atualizarBadge(resp.pendentes_total);
    renderizar();
  } catch (e) {
    tratarErro(e);
  }
}

function marcarNovos(dias) {
  const ids = dias.flatMap((d) => d.agendamentos.map((a) => a.id));
  if (estado.idsConhecidos === null) {
    estado.idsConhecidos = new Set(ids); // primeira carga: nada é "novo"
    return;
  }
  for (const id of ids) {
    if (!estado.idsConhecidos.has(id)) {
      estado.idsNovos.add(id);
      estado.idsConhecidos.add(id);
    }
  }
}

/* ===================== Renderização ===================== */
function renderizar() {
  const todos = estado.dias.flatMap((d) => d.agendamentos);
  const contar = (s) => todos.filter((a) => a.status === s).length;
  $("tot-geral").textContent = todos.length;
  $("tot-pendente").textContent = contar("pendente");
  $("tot-confirmado").textContent = contar("confirmado");
  $("tot-cancelado").textContent = contar("cancelado");
  $("tot-expirado").textContent = contar("expirado");

  const hojeIso = isoLocal(new Date());
  const blocos = [];
  for (const dia of estado.dias) {
    const itens = dia.agendamentos.filter((a) => estado.filtro === "todos" || a.status === estado.filtro);
    if (!itens.length) continue;
    blocos.push(
      el("div", { class: "dia-bloco" },
        el("div", { class: "dia-cab" },
          el("h3", { class: "dia-titulo" },
            tituloDia(dia.data),
            dia.data === hojeIso && el("span", { class: "dia-hoje" }, "• hoje")),
          el("span", { class: "dia-contador" },
            `${itens.length} agendamento${itens.length > 1 ? "s" : ""}`),
        ),
        itens.map(cartaoAgendamento),
      ),
    );
  }

  $("lista-dias").replaceChildren(
    ...(blocos.length
      ? blocos
      : [el("p", { class: "vazio-msg" }, "Nenhum agendamento para este mês/filtro.")]),
  );
}

/* Ícones vetoriais (traço fino, estilo Lucide) — texto fixo, sem dados do usuário */
const ICONES = {
  telefone: '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/>',
  tesoura: '<circle cx="6" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><line x1="20" y1="4" x2="8.12" y2="15.88"/><line x1="14.47" y1="14.48" x2="20" y2="20"/><line x1="8.12" y1="8.12" x2="12" y2="12"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  x: '<line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/>',
  remarcar: '<polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/>',
  mensagem: '<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>',
};

function icone(nome) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "ico");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = ICONES[nome];
  return svg;
}

/* "sexta-feira, 18 de dezembro" -> "Sexta-feira, 18 de dezembro" */
function tituloDia(iso) {
  const [a, m, d] = iso.split("-").map(Number);
  const t = new Date(a, m - 1, d).toLocaleDateString("pt-BR", { weekday: "long", day: "numeric", month: "long" });
  return t.charAt(0).toUpperCase() + t.slice(1);
}

function cartaoAgendamento(ag) {
  const botao = (classe, nomeIcone, texto, onclick, extra = {}) =>
    el("button", { class: `ag-btn ${classe}`, type: "button", onclick, ...extra }, icone(nomeIcone), texto);

  const acoes = [];
  if (ag.status === "pendente") {
    acoes.push(
      botao("ag-btn-ok", "check", "Confirmar", () => mudarStatus(ag, "confirmar")),
      botao("ag-btn-nao", "x", "Recusar", () => mudarStatus(ag, "cancelar")),
    );
  } else if (ag.status === "confirmado") {
    acoes.push(botao("ag-btn-nao", "x", "Cancelar", () => mudarStatus(ag, "cancelar")));
  }
  if (ag.status === "pendente" || ag.status === "confirmado") {
    acoes.push(botao("", "remarcar", "Remarcar", () => abrirRemarcacao(ag)));
  }
  acoes.push(
    botao("ag-btn-wa", "mensagem", "WhatsApp",
      () => abrirEditorMensagem({
        titulo: "💬 Mensagem para o cliente",
        agendamento: ag,
        texto: "Revise a mensagem antes de enviar:",
        whatsapp: ag.whatsapp,
      }),
      { title: "Revisar a mensagem e abrir conversa com o cliente" }),
  );

  const sep = () => el("span", { class: "ag-sep" }, "•");
  const criadoData = formatarDataCurta(ag.criado_em.slice(0, 10));
  const criadoHora = ag.criado_em.slice(11, 16);

  return el("div", { class: `agendamento ${ag.status}` },
    el("div", { class: "ag-hora" }, ag.hora),
    el("div", { class: "ag-info" },
      el("div", { class: "ag-l1" },
        el("span", { class: "ag-nome" }, ag.cliente_nome),
        el("span", { class: `ag-pill ${ag.status}` }, ROTULO_STATUS[ag.status]),
        estado.idsNovos.has(ag.id) && el("span", { class: "ag-pill novo" }, "Novo"),
      ),
      el("div", { class: "ag-l2" },
        icone("tesoura"),
        el("span", { class: "ag-servico" }, ag.servico_nome),
        sep(),
        el("span", { class: "ag-preco" }, formatarPreco(ag.servico_preco)),
      ),
      el("div", { class: "ag-l3" },
        el("span", {}, icone("telefone"), formatarTelefone(ag.cliente_whatsapp)),
        sep(),
        el("span", {}, `Pedido nº ${ag.id}`),
        sep(),
        el("span", { title: "Solicitado em" }, `${criadoData} ${criadoHora}`),
        ag.expira_em && sep(),
        ag.expira_em && el("span", { class: "ag-prazo", title: "Depois disso o horário é liberado" },
          `Confirmar até ${ag.expira_em.slice(8, 10)}/${ag.expira_em.slice(5, 7)} ${ag.expira_em.slice(11, 16)}`),
      ),
    ),
    el("div", { class: "ag-acoes" }, acoes),
  );
}

/* ===================== Ações: confirmar / recusar ===================== */
async function mudarStatus(ag, acao) {
  if (acao === "cancelar") {
    const verbo = ag.status === "pendente" ? "recusar" : "cancelar";
    const ok = confirm(`Deseja ${verbo} o agendamento de ${ag.cliente_nome} em ${formatarDataCurta(ag.data)} às ${ag.hora}?\nO horário voltará a ficar livre.`);
    if (!ok) return;
  }
  try {
    const resp = await api(`/api/admin/agendamentos/${ag.id}/${acao}`, { metodo: "PATCH" });
    estado.idsNovos.delete(ag.id);
    const confirmado = acao === "confirmar";
    abrirEditorMensagem({
      titulo: confirmado ? "✅ Agendamento confirmado" : "❌ Agendamento cancelado",
      agendamento: resp.agendamento,
      texto: confirmado
        ? "O horário está bloqueado. Revise a confirmação e envie ao cliente:"
        : "O horário foi liberado na agenda. Revise o aviso e envie ao cliente:",
      whatsapp: resp.whatsapp,
    });
    await carregarMes();
  } catch (e) {
    if (e.status === 400) await carregarMes(); // ex.: o pedido expirou com o painel aberto
    tratarErro(e);
  }
}

/* ===================== Editor da mensagem do WhatsApp ===================== */
const editor = { numero: "", padrao: "" };

function linkWhatsApp(numero, texto) {
  return `https://wa.me/${numero}?text=${encodeURIComponent(texto)}`;
}

function resumoAgendamento(ag, extra = []) {
  return [
    el("div", {}, el("strong", {}, "Cliente: "), ag.cliente_nome),
    el("div", {}, el("strong", {}, "Serviço: "), ag.servico_nome),
    el("div", {}, el("strong", {}, "Data: "), `${formatarDataCurta(ag.data)} às ${ag.hora}`),
    ...extra,
  ];
}

function atualizarLinkEditor() {
  const texto = $("msg-editor").value;
  const vazio = !texto.trim();
  const botao = $("msg-enviar");
  botao.href = vazio ? "#" : linkWhatsApp(editor.numero, texto);
  botao.classList.toggle("desativado", vazio);
  botao.setAttribute("aria-disabled", vazio ? "true" : "false");
  $("msg-contador").textContent = texto.length;
}

/**
 * Abre o editor com a mensagem padrão (vinda do backend) para o barbeiro revisar.
 * opts: { titulo, agendamento, texto, whatsapp: {numero, mensagem, url}, extraResumo }
 */
function abrirEditorMensagem({ titulo, agendamento, texto, whatsapp, extraResumo = [] }) {
  editor.numero = whatsapp.numero;
  editor.padrao = whatsapp.mensagem;

  $("msg-titulo").textContent = titulo;
  $("msg-resumo").replaceChildren(...resumoAgendamento(agendamento, extraResumo));
  $("msg-texto").textContent = texto;
  $("msg-destino").textContent = formatarTelefone(whatsapp.numero);
  $("msg-editor").value = whatsapp.mensagem;
  atualizarLinkEditor();

  $("modal-mensagem").classList.remove("oculto");
  $("msg-editor").focus();
  $("msg-editor").setSelectionRange(0, 0);
  $("msg-editor").scrollTop = 0;
}

function fecharEditorMensagem() {
  $("modal-mensagem").classList.add("oculto");
}

/* ===================== Remarcação ===================== */
const remarcacao = { ag: null, hora: null };

function abrirRemarcacao(ag) {
  remarcacao.ag = ag;
  remarcacao.hora = null;
  $("rem-resumo").replaceChildren(
    el("div", {}, el("strong", {}, "Cliente: "), ag.cliente_nome),
    el("div", {}, el("strong", {}, "Serviço: "), ag.servico_nome),
    el("div", {}, el("strong", {}, "Horário atual: "), `${formatarDataLonga(ag.data)} às ${ag.hora}`),
    el("div", {}, el("strong", {}, "Status: "), ROTULO_STATUS[ag.status], " (será mantido)"),
  );
  const hoje = isoLocal(new Date());
  $("rem-data").min = hoje;
  $("rem-data").value = ag.data >= hoje ? ag.data : hoje;
  $("rem-alerta").replaceChildren();
  $("rem-confirmar").disabled = true;
  $("modal-remarcar").classList.remove("oculto");
  carregarHorariosRemarcacao();
}

function fecharRemarcacao() {
  $("modal-remarcar").classList.add("oculto");
  remarcacao.ag = null;
}

const ROTULOS_SLOT = { livre: "Livre", pendente: "Aguardando", ocupado: "Ocupado", indisponivel: "Indisponível" };

async function carregarHorariosRemarcacao() {
  const data = $("rem-data").value;
  const lista = $("rem-horarios");
  remarcacao.hora = null;
  $("rem-confirmar").disabled = true;
  if (!data) {
    lista.replaceChildren(el("p", { class: "vazio-msg" }, "Escolha uma data."));
    return;
  }
  lista.replaceChildren(el("p", { class: "vazio-msg" }, "Carregando horários..."));
  try {
    const resp = await api(`/api/disponibilidade?data=${data}`);
    if (!resp.horarios.length) {
      lista.replaceChildren(el("p", { class: "vazio-msg" }, "Sem atendimento neste dia."));
      return;
    }
    const ag = remarcacao.ag;
    lista.replaceChildren(
      ...resp.horarios.map((h) => {
        const atual = data === ag.data && h.hora === ag.hora;
        const livre = h.status === "livre";
        return el("button", {
            type: "button",
            class: `slot ${h.status}`,
            disabled: !livre,
            title: atual ? "Horário atual deste agendamento" : ROTULOS_SLOT[h.status],
            onclick: livre ? (e) => selecionarHoraRemarcacao(h.hora, e.currentTarget) : null,
          },
          h.hora,
          el("small", {}, atual ? "Atual" : ROTULOS_SLOT[h.status]),
        );
      }),
    );
  } catch (e) {
    if (e.status === 401) return tratarErro(e);
    lista.replaceChildren(el("div", { class: "alerta alerta-erro" }, e.message));
  }
}

function selecionarHoraRemarcacao(hora, botao) {
  remarcacao.hora = hora;
  document.querySelectorAll("#rem-horarios .slot").forEach((b) => b.classList.toggle("selecionado", b === botao));
  $("rem-confirmar").disabled = false;
}

async function confirmarRemarcacao() {
  const ag = remarcacao.ag;
  const data = $("rem-data").value;
  if (!ag || !data || !remarcacao.hora) return;

  const botao = $("rem-confirmar");
  botao.disabled = true;
  botao.textContent = "Remarcando...";
  try {
    const resp = await api(`/api/admin/agendamentos/${ag.id}/remarcar`, {
      metodo: "PATCH",
      corpo: { data, hora: remarcacao.hora },
    });
    estado.idsNovos.delete(ag.id);
    fecharRemarcacao();
    abrirEditorMensagem({
      titulo: "🔄 Agendamento remarcado",
      agendamento: resp.agendamento,
      texto: "O horário antigo foi liberado e o novo está reservado. Revise o aviso e envie ao cliente:",
      whatsapp: resp.whatsapp,
      extraResumo: [
        el("div", {}, el("strong", {}, "Antes: "), `${formatarDataCurta(resp.anterior.data)} às ${resp.anterior.hora}`),
      ],
    });
    await carregarMes();
  } catch (e) {
    if (e.status === 401) return tratarErro(e);
    const tipo = e.status === 409 ? "aviso" : "erro";
    $("rem-alerta").replaceChildren(el("div", { class: `alerta alerta-${tipo}` }, `⚠ ${e.message}`));
    if (e.status === 409) await carregarHorariosRemarcacao();
  } finally {
    botao.textContent = "Confirmar remarcação";
    botao.disabled = !remarcacao.hora;
  }
}

/* ===================== Notificação de pendentes ===================== */
function atualizarBadge(total) {
  $("num-pendentes").textContent = total;
  $("badge-pendentes").classList.toggle("tem-pendentes", total > 0);
  document.title = total > 0 ? `(${total}) Painel | Fio Nobre` : "Painel | Fio Nobre";
  estado.ultimoTotalPendentes = total;
}

async function verificarPendentes() {
  try {
    const { total, ultimo_id: ultimoId } = await api("/api/admin/pendentes");
    // Compara pelo nº do pedido: o total pode não mudar se um pedido expira quando outro chega
    const chegouPedido = estado.ultimoIdPedido !== null && ultimoId > estado.ultimoIdPedido;
    if (chegouPedido) {
      mostrarToast(`🔔 Novo pedido recebido! (${total} pendente${total === 1 ? "" : "s"})`);
    }
    if (chegouPedido || total !== estado.ultimoTotalPendentes) await carregarMes();
  } catch (e) {
    if (e.status === 401) tratarErro(e);
  }
}

function mostrarToast(texto) {
  const t = $("toast");
  t.textContent = texto;
  t.classList.remove("oculto");
  clearTimeout(mostrarToast._timer);
  mostrarToast._timer = setTimeout(() => t.classList.add("oculto"), 6000);
}

/* ===================== Eventos ===================== */
$("btn-sair").addEventListener("click", sair);
$("mes-anterior").addEventListener("click", () => {
  estado.mes = new Date(estado.mes.getFullYear(), estado.mes.getMonth() - 1, 1);
  carregarMes();
});
$("mes-seguinte").addEventListener("click", () => {
  estado.mes = new Date(estado.mes.getFullYear(), estado.mes.getMonth() + 1, 1);
  carregarMes();
});
$("filtros").addEventListener("click", (e) => {
  const botao = e.target.closest(".filtro");
  if (!botao) return;
  document.querySelectorAll(".filtro").forEach((b) => b.classList.toggle("ativo", b === botao));
  estado.filtro = botao.dataset.status;
  renderizar();
});
// Editor de mensagem
$("msg-editor").addEventListener("input", atualizarLinkEditor);
$("msg-restaurar").addEventListener("click", () => {
  $("msg-editor").value = editor.padrao;
  atualizarLinkEditor();
  $("msg-editor").focus();
});
$("msg-fechar").addEventListener("click", fecharEditorMensagem);
$("msg-enviar").addEventListener("click", (e) => {
  if (!$("msg-editor").value.trim()) e.preventDefault();
});

// Remarcação
$("rem-data").addEventListener("change", () => {
  $("rem-alerta").replaceChildren();
  carregarHorariosRemarcacao();
});
$("rem-confirmar").addEventListener("click", confirmarRemarcacao);
$("rem-cancelar").addEventListener("click", fecharRemarcacao);

// Esc fecha a janela aberta
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  if (!$("modal-remarcar").classList.contains("oculto")) fecharRemarcacao();
  else if (!$("modal-mensagem").classList.contains("oculto")) fecharEditorMensagem();
});
$("badge-pendentes").addEventListener("click", () => $("filtros").querySelector('[data-status="pendente"]').click());

iniciar();
