/* Área do cliente: escolha de serviço, data/horário e envio do pedido. */

// Logo da barbearia: ÚNICO lugar com o caminho (usada no cabeçalho e nos círculos dos cards).
// Para trocar a logo, substitua o arquivo ou mude só esta linha.
const LOGO_URL = "img/logo-fio-nobre-256.jpg";

const estado = {
  servico: null,      // {id, nome, preco}
  mesVisivel: null,   // Date no dia 1 do mês exibido
  data: null,         // "AAAA-MM-DD"
  hora: null,         // "HH:MM"
};

const $ = (id) => document.getElementById(id);
const ROTULOS_SLOT = {
  livre: "Livre",
  pendente: "Aguardando",
  ocupado: "Ocupado",
  indisponivel: "Indisponível",
};

/* ===================== Passo 1: painel de cortes ===================== */
function icone(classes) {
  return el("i", { class: classes, "aria-hidden": "true" });
}

function miniaturaLogo() {
  const caixa = el("div", { class: "corte-logo" });
  const fallback = () => caixa.replaceChildren(icone("fa-solid fa-scissors"));
  if (!LOGO_URL) {
    fallback();
  } else {
    // alt vazio: a logo se repete em todos os cards, é decorativa (o nome do serviço já está no título)
    const img = el("img", { src: LOGO_URL, alt: "", loading: "lazy", decoding: "async", width: 64, height: 64 });
    img.addEventListener("error", fallback, { once: true });
    caixa.append(img);
  }
  return caixa;
}

/* Botão da direita conforme o tipo: avulso agenda, mensal chama no WhatsApp, adicional só informa */
function acaoDoCard(s) {
  if (s.categoria === "mensal") {
    return el("a", {
        class: "btn btn-assinar", href: s.whatsapp_url, target: "_blank", rel: "noopener noreferrer",
        "aria-label": `Quero o plano ${s.nome} (abre o WhatsApp)`,
      },
      icone("fa-brands fa-whatsapp"), "Quero este plano",
    );
  }
  if (s.categoria === "adicional") {
    return el("span", { class: "corte-aviso" }, icone("fa-solid fa-plus"), "No atendimento");
  }
  return el("button", {
      type: "button", class: "btn btn-agendar",
      "aria-label": `Agendar ${s.nome}`,
      onclick: () => selecionarServico(s),
    },
    icone("fa-regular fa-calendar-check"), "Agendar",
  );
}

function cardCorte(s) {
  const mensal = s.categoria === "mensal";
  return el("article", { class: `corte corte-${s.categoria}`, dataset: { id: s.id } },
    // Esquerda: logo circular
    miniaturaLogo(),
    // Centro: título, badge, descrição, preço • tempo
    el("div", { class: "corte-info" },
      el("div", { class: "corte-titulo" },
        el("h3", {}, s.nome),
        s.badge && el("span", { class: "corte-badge" }, s.badge),
      ),
      s.descricao && el("p", { class: "corte-descricao" }, s.descricao),
      el("div", { class: "corte-meta" },
        el("span", { class: "corte-preco" }, formatarPreco(s.preco), mensal && el("small", {}, "/mês")),
        !mensal && el("span", { class: "corte-separador", "aria-hidden": "true" }, "•"),
        !mensal && el("span", { class: "corte-tempo" }, icone("fa-regular fa-clock"), `${s.duracao_min} min`),
      ),
    ),
    // Direita: ação
    acaoDoCard(s),
  );
}

async function carregarServicos() {
  const lista = $("lista-servicos");
  try {
    const servicos = await api("/api/servicos");
    const avulsos = servicos.filter((s) => s.categoria !== "mensal");
    const planos = servicos.filter((s) => s.categoria === "mensal");
    estado.agendaveis = servicos.filter((s) => s.categoria === "avulso");
    lista.replaceChildren(...avulsos.map(cardCorte));
    $("lista-mensalistas").replaceChildren(...planos.map(cardCorte));
    $("area-mensalistas").classList.toggle("oculto", planos.length === 0);
  } catch (e) {
    lista.replaceChildren(el("div", { class: "alerta alerta-erro" }, e.message));
  }
}

function selecionarServico(servico) {
  const trocou = estado.servico && estado.servico.id !== servico.id;
  estado.servico = servico;
  // Cada serviço tem seus dias (ex.: corte de terça a quinta): ao trocar, refaz data e horário
  if (trocou) {
    estado.data = null;
    estado.hora = null;
    $("area-horarios").classList.add("oculto");
  }
  document.querySelectorAll(".corte-avulso").forEach((card) => {
    const ativo = Number(card.dataset.id) === servico.id;
    card.classList.toggle("selecionado", ativo);
    const botao = card.querySelector(".btn-agendar");
    botao.replaceChildren(
      icone(ativo ? "fa-solid fa-check" : "fa-regular fa-calendar-check"),
      ativo ? "Selecionado" : "Agendar",
    );
  });
  $("passo-data").classList.remove("desabilitado");
  mostrarAvisoDias(servico);
  atualizarResumo();
  if (!estado.mesVisivel) {
    const hoje = new Date();
    estado.mesVisivel = new Date(hoje.getFullYear(), hoje.getMonth(), 1);
    carregarCalendario();
  } else if (trocou) {
    carregarCalendario();
  }
  $("passo-data").scrollIntoView({ behavior: "smooth", block: "start" });
}

/* ===================== Aviso dos dias do serviço ===================== */
// dias_semana vem da API como [1,2,3] (0=segunda ... 6=domingo); null = todos os dias abertos
const NOMES_DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"];

// [1,2,3] -> "terça a quinta" · [1,3] -> "terça e quinta" · [1,3,5] -> "terça, quinta e sábado"
function descreverDias(dias) {
  const ordenados = [...dias].sort((a, b) => a - b);
  const seguidos = ordenados.every((d, i) => i === 0 || d === ordenados[i - 1] + 1);
  const nomes = ordenados.map((d) => NOMES_DIAS[d]);
  if (nomes.length === 1) return nomes[0];
  if (seguidos && nomes.length > 2) return `${nomes[0]} a ${nomes[nomes.length - 1]}`;
  return `${nomes.slice(0, -1).join(", ")} e ${nomes[nomes.length - 1]}`;
}

function mostrarAvisoDias(servico) {
  const caixa = $("aviso-dias-servico");
  const dias = servico.dias_semana;
  if (!dias || dias.length === 0) {
    caixa.classList.add("oculto");
    caixa.replaceChildren();
    return;
  }
  // Outros serviços com dias próprios que cobrem dias que este não atende (ex.: corte de sexta a domingo)
  const alternativas = (estado.agendaveis || []).filter((s) =>
    s.id !== servico.id && s.dias_semana && s.dias_semana.some((d) => !dias.includes(d)),
  );
  caixa.replaceChildren(
    icone("fa-solid fa-circle-info"),
    el("p", {},
      "Este serviço é atendido de ", el("strong", {}, descreverDias(dias)), ".",
      ...alternativas.map((s) => [
        ` Para ${descreverDias(s.dias_semana.filter((d) => !dias.includes(d)))}, escolha o `,
        el("button", { type: "button", class: "aviso-dias-link", onclick: () => selecionarServico(s) }, s.nome),
        ".",
      ]),
    ),
  );
  caixa.classList.remove("oculto");
}

/* ===================== Passo 2: calendário ===================== */
// O calendário só abre os dias em que o serviço escolhido é atendido
function filtroServico() {
  return estado.servico ? `&servico_id=${encodeURIComponent(estado.servico.id)}` : "";
}

async function carregarCalendario() {
  const m = estado.mesVisivel;
  const mesTxt = `${m.getFullYear()}-${String(m.getMonth() + 1).padStart(2, "0")}`;
  $("titulo-mes").textContent = m.toLocaleDateString("pt-BR", { month: "long", year: "numeric" });

  const hoje = new Date();
  $("mes-anterior").disabled =
    m.getFullYear() === hoje.getFullYear() && m.getMonth() === hoje.getMonth();

  const grade = $("calendario");
  try {
    const resumo = await api(`/api/disponibilidade/mes?mes=${mesTxt}${filtroServico()}`);
    renderizarCalendario(resumo.dias);
  } catch (e) {
    grade.replaceChildren(el("div", { class: "alerta alerta-erro", style: "grid-column:1/-1" }, e.message));
  }
}

function renderizarCalendario(dias) {
  const grade = $("calendario");
  const celulas = ["Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"].map((d) =>
    el("div", { class: "cal-semana" }, d),
  );

  const primeiroDiaSemana = estado.mesVisivel.getDay();
  for (let i = 0; i < primeiroDiaSemana; i++) celulas.push(el("div", { class: "cal-dia vazio" }));

  for (const dia of dias) {
    const numero = Number(dia.data.slice(8));
    let classe = "cal-dia";
    let legenda = "";
    if (!dia.aberto) classe += " fechado";
    else if (dia.livres === 0) { classe += " lotado"; legenda = "lotado"; }
    else classe += " disponivel";
    if (dia.data === estado.data) classe += " selecionado";

    const clicavel = dia.aberto && dia.livres > 0;
    celulas.push(
      el("button", {
          type: "button", class: classe, disabled: !clicavel,
          title: dia.aberto ? `${dia.livres} horário(s) livre(s)` : "Fechado",
          onclick: clicavel ? () => selecionarDia(dia.data) : null,
        },
        numero,
        legenda && el("small", {}, legenda),
      ),
    );
  }
  grade.replaceChildren(...celulas);
}

function mudarMes(delta) {
  const m = estado.mesVisivel;
  estado.mesVisivel = new Date(m.getFullYear(), m.getMonth() + delta, 1);
  carregarCalendario();
}

async function selecionarDia(dataIso) {
  estado.data = dataIso;
  estado.hora = null;
  document.querySelectorAll(".cal-dia").forEach((b) => b.classList.remove("selecionado"));
  carregarCalendario(); // re-renderiza com o dia selecionado
  $("area-horarios").classList.remove("oculto");
  $("titulo-dia").textContent = formatarDataLonga(dataIso);
  await carregarHorarios();
  atualizarResumo();
}

async function carregarHorarios() {
  const lista = $("lista-horarios");
  $("alerta-horarios").replaceChildren();
  lista.replaceChildren(el("p", { class: "vazio-msg" }, "Carregando horários..."));
  try {
    const resp = await api(`/api/disponibilidade?data=${estado.data}${filtroServico()}`);
    if (!resp.horarios.length) {
      lista.replaceChildren(el("p", { class: "vazio-msg" }, "Sem atendimento neste dia."));
      return;
    }
    lista.replaceChildren(
      ...resp.horarios.map((h) => {
        const livre = h.status === "livre";
        return el("button", {
            type: "button",
            class: `slot ${h.status}${h.hora === estado.hora ? " selecionado" : ""}`,
            disabled: !livre,
            title: ROTULOS_SLOT[h.status],
            onclick: livre ? () => selecionarHora(h.hora) : null,
          },
          h.hora,
          el("small", {}, ROTULOS_SLOT[h.status]),
        );
      }),
    );
  } catch (e) {
    lista.replaceChildren(el("div", { class: "alerta alerta-erro" }, e.message));
  }
}

function selecionarHora(hora) {
  estado.hora = hora;
  document.querySelectorAll(".slot").forEach((b) => {
    b.classList.toggle("selecionado", b.firstChild.textContent === hora);
  });
  $("passo-dados").classList.remove("desabilitado");
  atualizarResumo();
  $("passo-dados").scrollIntoView({ behavior: "smooth", block: "start" });
  $("nome").focus({ preventScroll: true });
}

/* ===================== Passo 3: dados e envio ===================== */
function atualizarResumo() {
  const { servico, data, hora } = estado;
  const resumo = $("resumo");
  if (!servico || !data || !hora) {
    resumo.textContent = "Selecione serviço, data e horário.";
    $("passo-dados").classList.add("desabilitado");
    return;
  }
  resumo.replaceChildren(
    el("div", {}, el("strong", {}, "Serviço: "), `${servico.nome} (${formatarPreco(servico.preco)})`),
    el("div", {}, el("strong", {}, "Data: "), formatarDataLonga(data)),
    el("div", {}, el("strong", {}, "Horário: "), hora),
  );
}

function mascaraTelefone(evento) {
  const d = evento.target.value.replace(/\D/g, "").slice(0, 11);
  let v = d;
  if (d.length > 2) v = `(${d.slice(0, 2)}) ${d.slice(2)}`;
  if (d.length > 7) v = `(${d.slice(0, 2)}) ${d.slice(2, d.length - 4)}-${d.slice(-4)}`;
  evento.target.value = v;
}

function mostrarAlerta(containerId, tipo, texto) {
  $(containerId).replaceChildren(el("div", { class: `alerta alerta-${tipo}` }, texto));
}

async function enviarAgendamento(evento) {
  evento.preventDefault();
  $("alerta-form").replaceChildren();

  const nome = $("nome").value.trim();
  const whatsapp = $("whatsapp").value;
  if (nome.length < 2) return mostrarAlerta("alerta-form", "erro", "Informe seu nome.");
  if (whatsapp.replace(/\D/g, "").length < 10)
    return mostrarAlerta("alerta-form", "erro", "Informe um WhatsApp válido com DDD.");

  const botao = $("btn-enviar");
  botao.disabled = true;
  botao.textContent = "Enviando...";

  try {
    const resp = await api("/api/agendamentos", {
      metodo: "POST",
      corpo: {
        nome,
        whatsapp,
        servico_id: estado.servico.id,
        data: estado.data,
        hora: estado.hora,
      },
    });
    mostrarSucesso(resp);
  } catch (e) {
    if (e.status === 409) {
      // Horário pego por outra pessoa: avisa e recarrega a agenda do dia
      estado.hora = null;
      atualizarResumo();
      mostrarAlerta("alerta-horarios", "aviso", `⚠ ${e.message}`);
      await carregarHorarios();
      carregarCalendario();
      $("passo-data").scrollIntoView({ behavior: "smooth" });
    } else {
      mostrarAlerta("alerta-form", "erro", e.message);
    }
  } finally {
    botao.disabled = false;
    botao.textContent = "Solicitar agendamento";
  }
}

function mostrarSucesso(resp) {
  const ag = resp.agendamento;
  $("fluxo").classList.add("oculto");
  $("tela-sucesso").classList.remove("oculto");
  $("resumo-final").replaceChildren(
    el("div", {}, el("strong", {}, "Pedido nº: "), ag.id),
    el("div", {}, el("strong", {}, "Nome: "), ag.cliente_nome),
    el("div", {}, el("strong", {}, "Serviço: "), ag.servico_nome),
    el("div", {}, el("strong", {}, "Data: "), formatarDataLonga(ag.data)),
    el("div", {}, el("strong", {}, "Horário: "), ag.hora),
    el("div", {}, el("strong", {}, "Status: "), el("span", { class: "etiqueta pendente" }, "Pendente")),
  );
  $("btn-whatsapp").href = resp.whatsapp_url; // link montado pelo backend
  window.scrollTo({ top: 0, behavior: "smooth" });
}

function novoAgendamento() {
  estado.data = null;
  estado.hora = null;
  $("form-agendamento").reset();
  $("alerta-form").replaceChildren();
  $("area-horarios").classList.add("oculto");
  $("tela-sucesso").classList.add("oculto");
  $("fluxo").classList.remove("oculto");
  atualizarResumo();
  carregarCalendario();
  window.scrollTo({ top: 0, behavior: "smooth" });
}

/* ===================== Detalhes do estabelecimento e contato ===================== */
const LINK_EXTERNO = { target: "_blank", rel: "noopener noreferrer" };

function iconePagamento(forma) {
  const f = forma.toLowerCase();
  if (f.includes("pix")) return "fa-brands fa-pix";
  if (f.includes("dinheiro")) return "fa-solid fa-money-bill-wave";
  if (f.includes("cart") || f.includes("crédito") || f.includes("débito")) return "fa-regular fa-credit-card";
  return "fa-solid fa-check";
}

async function carregarEstabelecimento() {
  let info;
  try {
    info = await api("/api/estabelecimento");
  } catch {
    $("estabelecimento").classList.add("oculto");
    return;
  }

  if (info.nome) $("info-nome").textContent = info.nome;

  // Localização -> Google Maps
  $("info-endereco").replaceChildren(
    info.maps_url
      ? el("a", { class: "link-mapa", href: info.maps_url, ...LINK_EXTERNO, title: "Abrir no Google Maps" },
          el("span", {}, info.endereco),
          icone("fa-solid fa-arrow-up-right-from-square"),
        )
      : el("p", { class: "vazio-msg" }, "Endereço não informado."),
  );

  // Atendimento
  $("info-atendimento").replaceChildren(
    ...info.atendimento.map((l) =>
      el("li", {},
        el("span", {}, l.dias),
        el("span", { class: l.horario === "Fechado" ? "fechado" : "" }, l.horario),
      ),
    ),
  );

  // Formas de pagamento
  $("info-pagamentos").replaceChildren(
    ...info.formas_pagamento.map((f) => el("li", {}, icone(iconePagamento(f)), f)),
  );

  // Redes sociais: o Instagram aparece em destaque com o @ do perfil
  const insta = info.redes_sociais.find((r) => r.icone === "instagram");
  const outras = info.redes_sociais.filter((r) => r !== insta);
  $("info-redes").replaceChildren(
    ...(info.redes_sociais.length
      ? [
          insta && el("a", {
              class: "rede-perfil", href: insta.url, ...LINK_EXTERNO,
              title: `Abrir ${insta.usuario} no Instagram`,
            },
            el("span", { class: "rede instagram" }, icone("fa-brands fa-instagram")),
            el("span", {}, insta.usuario),
          ),
          outras.length > 0 && el("div", { class: "redes" },
            outras.map((r) =>
              el("a", {
                  class: `rede ${r.icone}`, href: r.url, ...LINK_EXTERNO,
                  "aria-label": r.nome, title: r.nome,
                },
                icone(`fa-brands fa-${r.icone}`),
              ),
            ),
          ),
        ]
      : [el("p", { class: "vazio-msg" }, "Em breve.")]),
  );

  // Contato (WhatsApp + telefone)
  const c = info.contato;
  $("info-contato").replaceChildren(
    "Dúvidas ou imprevistos? Fale com o barbeiro pelo WhatsApp ",
    el("a", { href: c.whatsapp_url, ...LINK_EXTERNO }, icone("fa-brands fa-whatsapp"), ` ${c.telefone}`),
    " ou ",
    el("a", { class: "tel", href: c.tel_url }, icone("fa-solid fa-phone"), " ligue"),
    ".",
  );
}

/* ===================== Inicialização ===================== */
function aplicarLogoTopo() {
  const img = $("logo-topo");
  if (!LOGO_URL) return img.remove();
  img.addEventListener("error", () => img.remove(), { once: true }); // sem logo, fica só o nome
  img.src = LOGO_URL;
}

aplicarLogoTopo();
$("mes-anterior").addEventListener("click", () => mudarMes(-1));
$("mes-seguinte").addEventListener("click", () => mudarMes(1));
$("whatsapp").addEventListener("input", mascaraTelefone);
$("form-agendamento").addEventListener("submit", enviarAgendamento);
$("btn-novo").addEventListener("click", novoAgendamento);
carregarServicos();
carregarEstabelecimento();
