// --- Step 8 (optional): finishing the exported video -------------------------
// After an export the user can replace the picture of some stretches with
// clips from any source (main video, extra links, the export itself), put
// logos over the whole video or over parts of it, and add music under it,
// then render again. The backend always starts from the export, so the
// settings can be changed and rendered again any number of times.
//
// Loaded after app.js and broll.js — uses their `state`, `t`, `formatTime`,
// `showStep`, `postForm`, the shared `broll.sources` and the clip picker
// (openPicker / renderFillMeter / renderClipList with a part that brings its
// own save() and render()).

const finish = {
  settings: { replacements: [], logos: [], music: null },
  parts: [], // one picker-compatible part object per replacement (stable identity)
  logos: [], // saved logo file names
  musicTracks: [],
  pollTimer: null,
};

function finishUrl(path = "") {
  return `/api/finish${path}`;
}

function finishStatus(text) {
  document.getElementById("finishStatus").textContent = text;
}

// "83.5", "1:23.5" or "0:01:23.5" -> seconds (null if it can't be read).
function parseTimeInput(text) {
  const value = String(text || "").trim().replace(",", ".");
  if (!value) return null;
  const pieces = value.split(":").map(Number);
  if (pieces.some((n) => !Number.isFinite(n) || n < 0)) return null;
  return pieces.reduce((total, n) => total * 60 + n, 0);
}

// --- Showing the step --------------------------------------------------------

async function showFinishStep() {
  showStep("stepFinish");
  const data = await fetchFinish();
  if (!data) return;
  const preview = document.getElementById("finishPreview");
  if (data.export) {
    // The export can be rendered again under the same name: don't reuse a cached copy.
    preview.src = `${data.export.url}?v=${Date.now()}`;
  }
  document.getElementById("finishResult").style.display = "none";
  document.getElementById("finishDownloadLink").style.display = "none";
  finishStatus("");
}

function hideFinishStep() {
  if (broll.picker && broll.picker.part.isFinishPart) closePicker();
  document.getElementById("stepFinish").style.display = "none";
}

async function fetchFinish() {
  const response = await fetch(finishUrl(`?project_id=${encodeURIComponent(state.projectId)}`));
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    finishStatus(t("finish_load_failed", { detail: err.detail || response.statusText }));
    return null;
  }
  const data = await response.json();
  applyFinishData(data);
  return data;
}

function applyFinishData(data) {
  broll.sources = data.sources;
  finish.settings = data.settings;
  finish.logos = data.logos;
  finish.musicTracks = data.music_tracks;
  syncFinishParts();
  renderSources(); // both source lists (also calls onFinishSourcesChanged)
  pollSourcesIfNeeded();
  renderLogoSelect();
  renderLogoList();
  renderFinishMusic(data.music_default_db);
}

// Called by broll.js whenever the shared source list changes.
function onFinishSourcesChanged() {
  if (document.getElementById("stepFinish").style.display === "block") renderReplacements();
}

async function saveFinishSettings() {
  const data = await postForm(finishUrl("/settings"), {
    project_id: state.projectId,
    settings_json: JSON.stringify(finish.settings),
  });
  finish.settings = data.settings;
  syncFinishParts();
  renderReplacements();
  renderLogoList();
  return data;
}

async function trySave() {
  try {
    await saveFinishSettings();
    finishStatus("");
  } catch (err) {
    finishStatus(t("finish_save_failed", { detail: err.message }));
    // Show what the server actually has.
    await fetchFinish();
  }
}

// --- Player position --------------------------------------------------------

const finishPreviewEl = document.getElementById("finishPreview");
finishPreviewEl.addEventListener("timeupdate", () => {
  document.getElementById("finishPlayerTime").textContent = formatTime(finishPreviewEl.currentTime);
});

document.querySelectorAll("[data-take-time]").forEach((button) => {
  button.addEventListener("click", () => {
    document.getElementById(button.dataset.takeTime).value = formatTime(finishPreviewEl.currentTime);
  });
});

// --- Replaced footage ----------------------------------------------------------

function syncFinishParts() {
  // Keep part objects stable (the open picker holds on to one).
  finish.parts = finish.settings.replacements.map((replacement, i) => {
    const part = finish.parts[i] || makeFinishPart();
    part.index = i;
    part.start = replacement.start;
    part.end = replacement.end;
    part.clips = replacement.clips;
    part.estimate_seconds = replacement.end - replacement.start;
    part.title = `${formatTime(replacement.start)} → ${formatTime(replacement.end)}`;
    return part;
  });
  if (broll.picker && broll.picker.part.isFinishPart && !finish.parts.includes(broll.picker.part)) closePicker();
}

function makeFinishPart() {
  const part = {
    isFinishPart: true,
    async save(clips) {
      finish.settings.replacements[part.index].clips = clips;
      await saveFinishSettings();
    },
    render: renderReplacements,
    showError(message) {
      finishStatus(t("finish_save_failed", { detail: message }));
    },
  };
  return part;
}

function renderReplacements() {
  const container = document.getElementById("finishReplacements");
  const open = broll.picker && broll.picker.part.isFinishPart ? broll.picker : null;
  if (open) open.el.remove();
  container.innerHTML = "";

  finish.parts.forEach((part, i) => {
    const card = document.createElement("div");
    card.className = "broll-part finish-part";

    const head = document.createElement("div");
    head.className = "chunk-head";
    const title = document.createElement("span");
    title.className = "chunk-index";
    title.textContent = t("finish_replacement_title", { range: part.title });
    const length = document.createElement("span");
    length.className = "chunk-slot";
    length.textContent = t("broll_needs", { seconds: fmtSeconds(part.estimate_seconds) });
    const jump = iconButton("▶", t("finish_replacement_play_title"), () => {
      finishPreviewEl.currentTime = part.start;
      finishPreviewEl.play();
    });
    const remove = iconButton("✕", t("finish_replacement_remove_title"), async () => {
      if (broll.picker && broll.picker.part === part) closePicker();
      finish.settings.replacements.splice(i, 1);
      finish.parts.splice(i, 1);
      await trySave();
    });
    head.append(title, length, jump, remove);
    card.append(head, renderFillMeter(part), renderClipList(part));

    if (broll.openPart !== part) {
      const row = document.createElement("div");
      row.className = "row";
      const chooseBtn = document.createElement("button");
      chooseBtn.textContent = t("broll_choose_button");
      chooseBtn.addEventListener("click", () => openPicker(part));
      row.append(chooseBtn);
      card.append(row);
    } else if (open) {
      card.append(open.el);
    }
    container.append(card);
  });
}

document.getElementById("finishAddSourceBtn").addEventListener("click", () =>
  addSourceFromInput("finishUrlInput", "finishStatus")
);
document.getElementById("finishUrlInput").addEventListener("keydown", (e) => {
  if (e.key === "Enter") addSourceFromInput("finishUrlInput", "finishStatus");
});

document.getElementById("finishAddReplBtn").addEventListener("click", async () => {
  const start = parseTimeInput(document.getElementById("finishReplStart").value);
  const end = parseTimeInput(document.getElementById("finishReplEnd").value);
  if (start == null || end == null || end - start < 0.1) {
    finishStatus(t("finish_bad_range"));
    return;
  }
  finish.settings.replacements.push({ start, end, clips: [] });
  await trySave();
  document.getElementById("finishReplStart").value = "";
  document.getElementById("finishReplEnd").value = "";
  // Go straight to picking footage for the new stretch.
  const part = finish.parts.find((p) => Math.abs(p.start - start) < 0.01);
  if (part) openPicker(part);
});

// --- Logos ---------------------------------------------------------------------

function renderLogoSelect() {
  const select = document.getElementById("finishLogoSelect");
  const previous = select.value;
  select.innerHTML = "";
  if (!finish.logos.length) {
    const option = document.createElement("option");
    option.value = "";
    option.textContent = t("finish_no_logos");
    select.append(option);
  }
  for (const name of finish.logos) {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    select.append(option);
  }
  if (finish.logos.includes(previous)) select.value = previous;
  updateLogoThumb();
}

function updateLogoThumb() {
  const name = document.getElementById("finishLogoSelect").value;
  const thumb = document.getElementById("finishLogoThumb");
  if (name) thumb.src = `/api/logos/file/${encodeURIComponent(name)}`;
  else thumb.removeAttribute("src");
  document.getElementById("finishLogoDeleteBtn").style.display = name ? "" : "none";
}

document.getElementById("finishLogoSelect").addEventListener("change", updateLogoThumb);
document.getElementById("finishLogoAddBtn").addEventListener("click", () =>
  document.getElementById("finishLogoFileInput").click()
);
document.getElementById("finishLogoFileInput").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  const formData = new FormData();
  formData.append("logo", file);
  const response = await fetch("/api/logos", { method: "POST", body: formData });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    finishStatus(t("finish_save_failed", { detail: data.detail || response.statusText }));
    return;
  }
  finish.logos = data.logos;
  renderLogoSelect();
  document.getElementById("finishLogoSelect").value = data.uploaded;
  updateLogoThumb();
});

document.getElementById("finishLogoDeleteBtn").addEventListener("click", async () => {
  const name = document.getElementById("finishLogoSelect").value;
  if (!name) return;
  if (finish.settings.logos.some((l) => l.name === name)) {
    finishStatus(t("finish_logo_in_use"));
    return;
  }
  if (!confirm(t("finish_logo_delete_confirm", { name }))) return;
  try {
    const data = await postForm("/api/logos/delete", { name });
    finish.logos = data.logos;
    renderLogoSelect();
  } catch (err) {
    finishStatus(t("finish_save_failed", { detail: err.message }));
  }
});

document.getElementById("finishLogoWhole").addEventListener("change", (e) => {
  document.getElementById("finishLogoTimes").style.display = e.target.checked ? "none" : "";
});

document.getElementById("finishAddLogoBtn").addEventListener("click", async () => {
  const name = document.getElementById("finishLogoSelect").value;
  if (!name) {
    finishStatus(t("finish_need_logo"));
    return;
  }
  const whole = document.getElementById("finishLogoWhole").checked;
  const logo = {
    name,
    position: document.getElementById("finishLogoPosition").value,
    size: parseFloat(document.getElementById("finishLogoSize").value) || 12,
    opacity: parseFloat(document.getElementById("finishLogoOpacity").value) || 100,
    whole,
  };
  if (!whole) {
    logo.start = parseTimeInput(document.getElementById("finishLogoStart").value);
    logo.end = parseTimeInput(document.getElementById("finishLogoEnd").value);
    if (logo.start == null || logo.end == null || logo.end - logo.start < 0.1) {
      finishStatus(t("finish_bad_range"));
      return;
    }
  }
  finish.settings.logos.push(logo);
  await trySave();
});

function renderLogoList() {
  const list = document.getElementById("finishLogoList");
  list.innerHTML = "";
  finish.settings.logos.forEach((logo, i) => {
    const row = document.createElement("li");
    row.className = "clip-row";
    const thumb = document.createElement("img");
    thumb.className = "logo-thumb";
    thumb.src = `/api/logos/file/${encodeURIComponent(logo.name)}`;
    const name = document.createElement("span");
    name.className = "clip-source";
    name.textContent = logo.name;
    const info = document.createElement("span");
    info.className = "clip-range";
    const when = logo.whole
      ? t("finish_logo_whole_label")
      : `${formatTime(logo.start)} → ${formatTime(logo.end)}`;
    info.textContent = `${t("finish_pos_" + logo.position.replace("-", "_"))} · ${logo.size}% · ${logo.opacity}% · ${when}`;
    const remove = iconButton("✕", t("finish_logo_remove_title"), async () => {
      finish.settings.logos.splice(i, 1);
      await trySave();
    });
    row.append(thumb, name, info, remove);
    list.append(row);
  });
}

// --- Music -----------------------------------------------------------------------

function renderFinishMusic(defaultDb) {
  const select = document.getElementById("finishMusicSelect");
  select.innerHTML = "";
  const none = document.createElement("option");
  none.value = "";
  none.textContent = t("finish_music_none");
  select.append(none);
  for (const name of finish.musicTracks) {
    const option = document.createElement("option");
    option.value = name;
    option.textContent = name;
    select.append(option);
  }
  const music = finish.settings.music;
  select.value = music && finish.musicTracks.includes(music.track) ? music.track : "";
  document.getElementById("finishMusicDb").value = music ? music.db : defaultDb ?? -20;
  updateFinishMusicPreview();
}

function updateFinishMusicPreview() {
  const name = document.getElementById("finishMusicSelect").value;
  const preview = document.getElementById("finishMusicPreview");
  document.getElementById("finishMusicVolumeRow").style.display = name ? "" : "none";
  if (name) {
    const src = `/api/music/file/${encodeURIComponent(name)}`;
    if (!preview.src.endsWith(src)) preview.src = src;
  } else {
    preview.removeAttribute("src");
  }
  // Roughly how loud it will be: the browser can't go above 100%.
  const db = parseFloat(document.getElementById("finishMusicDb").value) || 0;
  preview.volume = Math.min(1, Math.pow(10, db / 20));
}

async function saveFinishMusic() {
  const track = document.getElementById("finishMusicSelect").value;
  const db = parseFloat(document.getElementById("finishMusicDb").value);
  finish.settings.music = track ? { track, db: Number.isFinite(db) ? db : -20 } : null;
  updateFinishMusicPreview();
  await trySave();
}

document.getElementById("finishMusicSelect").addEventListener("change", saveFinishMusic);
document.getElementById("finishMusicDb").addEventListener("change", saveFinishMusic);
document.getElementById("finishMusicAddBtn").addEventListener("click", () =>
  document.getElementById("finishMusicFileInput").click()
);
document.getElementById("finishMusicFileInput").addEventListener("change", async (e) => {
  const file = e.target.files[0];
  e.target.value = "";
  if (!file) return;
  const formData = new FormData();
  formData.append("music", file);
  const response = await fetch("/api/music", { method: "POST", body: formData });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    finishStatus(t("finish_save_failed", { detail: data.detail || response.statusText }));
    return;
  }
  finish.musicTracks = data.tracks;
  renderFinishMusic(-20);
  document.getElementById("finishMusicSelect").value = file.name;
  await saveFinishMusic();
});

// --- Render ------------------------------------------------------------------------

document.getElementById("finishRenderBtn").addEventListener("click", async () => {
  if (broll.picker && broll.picker.part.isFinishPart) closePicker();
  document.getElementById("finishResult").style.display = "none";
  document.getElementById("finishDownloadLink").style.display = "none";
  try {
    await postForm(finishUrl("/render"), { project_id: state.projectId });
  } catch (err) {
    finishStatus(t("finish_render_failed", { detail: err.message }));
    return;
  }
  pollFinishRender();
});

function pollFinishRender() {
  if (finish.pollTimer) clearInterval(finish.pollTimer);
  const startedAt = Date.now();
  finishStatus(t("finish_rendering", { elapsed: 0 }));

  finish.pollTimer = setInterval(async () => {
    const response = await fetch(finishUrl(`?project_id=${encodeURIComponent(state.projectId)}`));
    if (!response.ok) return;
    const data = await response.json();
    const elapsed = Math.round((Date.now() - startedAt) / 1000);
    if (data.status === "rendering") {
      finishStatus(t("finish_rendering", { elapsed }));
      return;
    }
    clearInterval(finish.pollTimer);
    finish.pollTimer = null;
    if (data.status === "error") {
      finishStatus(t("finish_render_failed", { detail: data.error }));
      return;
    }
    finishStatus(t("finish_done", { elapsed }));
    const url = `${data.download_url}?v=${Date.now()}`;
    const link = document.getElementById("finishDownloadLink");
    link.href = data.download_url;
    link.style.display = "inline-block";
    const result = document.getElementById("finishResult");
    result.src = url;
    result.style.display = "block";
  }, 1500);
}
