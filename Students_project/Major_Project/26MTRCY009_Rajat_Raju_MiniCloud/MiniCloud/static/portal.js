const $ = (id) => document.getElementById(id),
  modal = $("modal"),
  deploy = $("deploy");
let timer,
  busy = false;
function notice(msg = "") {
  $("notice").hidden = !msg;
  $("notice").textContent = msg;
}
async function api(path, method = "GET", data) {
  const headers = { Authorization: "Bearer " + (sessionStorage.token || "") };
  let body = data;
  if (data && !(data instanceof FormData)) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(data);
  }
  const r = await fetch("/api/" + path, { method, headers, body });
  const result = await r.json();
  if (!r.ok) {
    if (r.status === 401) delete sessionStorage.token;
    throw Error(result.error || r.status);
  }
  return result;
}
async function task(fn) {
  if (busy) return;
  busy = true;
  notice();
  try {
    await fn();
  } catch (e) {
    notice(e.message);
  } finally {
    busy = false;
    await refresh();
  }
}
$("login").onsubmit = (e) => {
  e.preventDefault();
  const form = e.target;
  task(async () => {
    sessionStorage.token = (
      await api(
        e.submitter.value,
        "POST",
        Object.fromEntries(new FormData(form)),
      )
    ).token;
    form.reset();
  });
};
$("out").onclick = () =>
  task(async () => {
    try {
      await api("logout", "POST");
    } finally {
      sessionStorage.clear();
      location.reload();
    }
  });
for (const btn of document.querySelectorAll("nav button"))
  btn.onclick = () => {
    for (const b of document.querySelectorAll("nav button")) {
      $(b.dataset.page).hidden = b !== btn;
      b.classList.toggle("active", b === btn);
    }
  };
$("generate").onclick = () =>
  task(async () => {
    $("secret").textContent = (await api("key", "POST")).key;
  });
$("revoke").onclick = () =>
  task(async () => {
    await api("key", "DELETE");
    $("secret").textContent = "Revoked";
  });
function show(title, form = false) {
  $("title").textContent = title;
  deploy.hidden = !form;
  $("detail").replaceChildren();
  modal.showModal();
}
$("close").onclick = () => modal.close();
modal.onclose = () => timer?.abort();
$("new").onclick = () => {
  deploy.reset();
  deploy.elements.mode.onchange();
  show("New deployment", true);
};
deploy.elements.mode.onchange = () => {
  const shell = deploy.elements.mode.value === "shell";
  $("upload").hidden = shell;
  deploy.elements.file.required = !shell;
  deploy.elements.file.disabled = shell;
};
deploy.onsubmit = (e) => {
  e.preventDefault();
  modal.close();
  task(async () => {
    notice(
      "Building your service… The first image download can take a few minutes.",
    );
    await api("apps", "POST", new FormData(deploy));
    notice();
    document.querySelector("nav button").click();
  });
};
function manage(a, action) {
  const path = "apps/" + a.id;
  if (action === "Logs") {
    show(a.name + " · Live logs");
    const pre = document.createElement("pre");
    $("detail").append(pre);
    const controller = new AbortController();
    timer = controller;
    async function follow() {
      try {
        const response = await fetch("/api/" + path + "/logs?follow=1", {
          headers: { Authorization: "Bearer " + sessionStorage.token },
          signal: controller.signal,
        });
        if (!response.ok) throw Error("Logs unavailable");
        const reader = response.body
          .pipeThrough(new TextDecoderStream())
          .getReader();
        let buffer = "";
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += value;
          const lines = buffer.split("\n");
          buffer = lines.pop();
          for (const line of lines)
            pre.textContent = JSON.parse(line).logs || "Waiting for output…";
        }
      } catch (e) {
        if (!controller.signal.aborted) pre.textContent = e.message;
      }
    }
    follow();
    return;
  }
  if (action === "Shell") {
    show("Ubuntu shell");
    const pre = document.createElement("pre");
    pre.textContent = "docker exec -it " + a.containers[0] + " /bin/bash";
    $("detail").textContent = "Run on the Docker host as the lab operator.";
    $("detail").append(pre);
    return;
  }
  if (action === "Delete") {
    if (confirm("Delete this service and any persistent data?"))
      task(() => api(path, "DELETE"));
    return;
  }
  let data;
  if (action === "Scale") {
    const n = prompt("Number of replicas (1–3)", a.desired);
    if (!n) return;
    data = { count: Number(n) };
  }
  if (action === "Env") {
    const value = prompt(
      "Replace all APP_ variables with JSON. Existing names: " +
        a.variables.join(", "),
      '{"APP_MESSAGE":"Welcome to MiniCloud"}',
    );
    if (!value) return;
    try {
      data = JSON.parse(value);
      if (!data) throw Error();
    } catch {
      return notice("Invalid JSON");
    }
  }
  task(async () => {
    notice("Applying changes…");
    await api(path + "/" + action.toLowerCase(), "POST", data);
    notice();
  });
}
function service(a) {
  const card = document.createElement("article");
  card.className = "card";
  const up = a.status === "running";
  const actions = ["Logs"];
  if (["running", "stopped"].includes(a.status)) {
    actions.push(...(up ? ["Stop", "Restart"] : ["Start"]));
    if (a.mode === "web") actions.push("Scale");
    if (a.mode !== "shell") actions.push("Env");
    else if (up) actions.push("Shell");
  }
  if (a.status !== "building") actions.push("Delete");
  card.innerHTML =
    '<div class="row"><strong>' +
    a.name +
    '</strong><span class="pill ' +
    a.status +
    '">' +
    a.status +
    "</span>" +
    (a.url
      ? '<a target="_blank" rel="noopener" href="' + a.url + '">Open ↗</a>'
      : "") +
    "</div><p>" +
    { web: "Web app", data: "Persistent app", shell: "Ubuntu · IaaS" }[a.mode] +
    " &nbsp; / &nbsp; " +
    a.containers.length +
    " active &nbsp; / &nbsp; " +
    a.mib.toFixed(1) +
    ' MiB used &nbsp; / &nbsp; 0.5 CPU and 256 MiB per instance</p><div class="actions"></div>';
  for (const action of actions) {
    const b = document.createElement("button");
    b.textContent = action;
    b.onclick = () => manage(a, action);
    if (action === "Delete") b.className = "danger";
    card.lastChild.append(b);
  }
  return card;
}
async function refresh() {
  const signed = !!sessionStorage.token;
  $("login").hidden = signed;
  $("workspace").hidden = $("out").hidden = !signed;
  if (!signed) return;
  try {
    const { apps, bill, name } = await api("apps");
    $("user").textContent = name;
    const total = bill.reduce((s, a) => s + a.cost, 0);
    const stats = [
      ["Services", apps.length],
      ["Live instances", apps.reduce((s, a) => s + a.containers.length, 0)],
      [
        "Memory in use",
        apps.reduce((s, a) => s + a.mib, 0).toFixed(1) + " MiB",
      ],
      ["Total usage", "₹" + total.toFixed(4)],
    ];
    $("stats").innerHTML = stats
      .map(([k, v]) => "<div>" + k + "<b>" + v + "</b></div>")
      .join("");
    $("apps").replaceChildren(...apps.map(service));
    if (!apps.length)
      $("apps").innerHTML =
        '<div class="card"><h2>Deploy your first service</h2>Choose New deployment and upload samples/hello.zip to start.</div>';
    $("bill").innerHTML =
      "<h2>Usage statement · ₹" +
      total.toFixed(4) +
      "</h2><p>₹2 per container-hour + ₹1 per GiB-hour · Simulated charges, sampled every 5 seconds</p><table><tr><th>Service</th><th>Container-hours</th><th>GiB-hours</th><th>Charge</th></tr>" +
      bill
        .map(
          (a) =>
            "<tr><td>" +
            a.name +
            (a.deleted ? " (deleted)" : "") +
            "</td><td>" +
            a.hours.toFixed(5) +
            "</td><td>" +
            a.gib_hours.toFixed(5) +
            "</td><td>₹" +
            a.cost.toFixed(4) +
            "</td></tr>",
        )
        .join("") +
      "</table>";
  } catch (e) {
    notice(e.message);
    if (!sessionStorage.token) location.reload();
  }
}
refresh();
setInterval(() => {
  if (!busy && !modal.open) refresh();
}, 5000);
