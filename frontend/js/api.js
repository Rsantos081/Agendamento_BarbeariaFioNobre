/* Wrapper simples do fetch() para consumir a API REST. */
// Publicado, o Flask serve o site e a API no mesmo endereço, então o caminho é relativo.
// Só no computador, com o frontend em outra porta (ex.: Live Server), aponta para o Flask na 5000.
const RODANDO_LOCAL = ["localhost", "127.0.0.1", ""].includes(window.location.hostname);
const API_BASE = RODANDO_LOCAL && window.location.port !== "5000" ? "http://127.0.0.1:5000" : "";

class ApiErro extends Error {
  constructor(mensagem, status) {
    super(mensagem);
    this.status = status;
  }
}

async function api(caminho, { metodo = "GET", corpo } = {}) {
  let resposta;
  try {
    resposta = await fetch(API_BASE + caminho, {
      method: metodo,
      credentials: "include", // envia o cookie de sessão (painel)
      headers: corpo ? { "Content-Type": "application/json" } : {},
      body: corpo ? JSON.stringify(corpo) : undefined,
    });
  } catch {
    throw new ApiErro("Não foi possível conectar ao servidor.", 0);
  }

  const dados = await resposta.json().catch(() => ({}));
  if (!resposta.ok) {
    throw new ApiErro(dados.erro || `Erro ${resposta.status}`, resposta.status);
  }
  return dados;
}

/* Helpers de formatação compartilhados */
function formatarDataLonga(iso) {
  const [a, m, d] = iso.split("-").map(Number);
  return new Date(a, m - 1, d).toLocaleDateString("pt-BR", {
    weekday: "long", day: "2-digit", month: "long",
  });
}

function formatarDataCurta(iso) {
  const [a, m, d] = iso.split("-");
  return `${d}/${m}/${a}`;
}

function formatarPreco(valor) {
  return valor.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
}

function formatarTelefone(digitos) {
  // 5511999998888 -> (11) 99999-8888
  const n = digitos.replace(/^55/, "");
  if (n.length === 11) return `(${n.slice(0, 2)}) ${n.slice(2, 7)}-${n.slice(7)}`;
  if (n.length === 10) return `(${n.slice(0, 2)}) ${n.slice(2, 6)}-${n.slice(6)}`;
  return digitos;
}

function isoLocal(data) {
  const p = (n) => String(n).padStart(2, "0");
  return `${data.getFullYear()}-${p(data.getMonth() + 1)}-${p(data.getDate())}`;
}

/* Cria elemento de forma segura (sem innerHTML com dados do usuário) */
function el(tag, props = {}, ...filhos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "class") e.className = v;
    else if (k === "dataset") Object.assign(e.dataset, v);
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) e.setAttribute(k, v === true ? "" : v);
  }
  for (const f of filhos.flat()) {
    if (f == null || f === false) continue;
    e.append(f instanceof Node ? f : document.createTextNode(String(f)));
  }
  return e;
}
