/* Login do painel do barbeiro. */
const form = document.getElementById("form-login");
const alerta = document.getElementById("alerta");
const botao = document.getElementById("btn-entrar");

// Já logado? Vai direto para o painel.
api("/api/admin/me").then(() => (window.location.href = "painel.html")).catch(() => {});

form.addEventListener("submit", async (evento) => {
  evento.preventDefault();
  alerta.replaceChildren();
  botao.disabled = true;
  botao.textContent = "Entrando...";
  try {
    await api("/api/admin/login", {
      metodo: "POST",
      corpo: {
        usuario: document.getElementById("usuario").value.trim(),
        senha: document.getElementById("senha").value,
      },
    });
    window.location.href = "painel.html";
  } catch (e) {
    alerta.replaceChildren(el("div", { class: "alerta alerta-erro" }, e.message));
    botao.disabled = false;
    botao.textContent = "Entrar";
  }
});
