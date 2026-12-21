const imageInput = document.getElementById("listingImage");
const fileName = document.getElementById("fileName");
const analysisForm = document.getElementById("analysisForm");
const listingUrl = document.getElementById("listingUrl");
const formMessage = document.getElementById("formMessage");

const phoneForm = document.getElementById("phoneForm");
const phoneMessage = document.getElementById("phoneMessage");

const resultSection = document.getElementById("resultSection");
const resultContent = document.getElementById("resultContent");
const manualInfoSection = document.getElementById("manualInfoSection");
const completeInfoForm = document.getElementById("completeInfoForm");

let extractedProductInfo = null;
let extractedText = "";

function escapeHTML(value) {
    return String(value ?? "").replace(/[&<>"']/g, ch => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#039;"
    })[ch]);
}

function formatNumber(value) {
    if (value === null || value === undefined || value === "") return "Non disponible";
    return Number(value).toLocaleString("fr-FR", { maximumFractionDigits: 2 });
}

function setMessage(el, message, type = "loading") {
    if (!el) return;
    el.textContent = message;
    el.className = "form-message " + type;
}

if (imageInput) {
    imageInput.addEventListener("change", function () {
        fileName.textContent = this.files.length
            ? "Photo sélectionnée : " + this.files[0].name
            : "Aucune photo sélectionnée";
    });
}

if (analysisForm) {
    analysisForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        const url = listingUrl.value.trim();
        const image = imageInput.files[0];

        if (!url && !image) {
            setMessage(formMessage, "Veuillez fournir un lien ou une photo.", "error");
            return;
        }
        if (url && image) {
            setMessage(formMessage, "Choisissez une seule méthode : lien OU photo.", "error");
            return;
        }

        const formData = new FormData();
        if (url) formData.append("listingUrl", url);
        else formData.append("listingImage", image);

        setMessage(formMessage, "Lecture et extraction automatique des informations...");
        resultSection.hidden = true;
        manualInfoSection.hidden = true;
        extractedProductInfo = null;
        extractedText = "";

        try {
            const response = await fetch("/analyze", { method: "POST", body: formData });
            const data = await response.json();

            if (!response.ok || !data.product_info) {
                throw new Error(data.message || "Erreur pendant la lecture de l'annonce.");
            }

            extractedProductInfo = data.product_info;
            extractedText = data.extracted_text || "";
            const info = extractedProductInfo;
            const sourceLabel = data.source_type === "url" ? "Lien analysé" : "OCR terminé";

            resultContent.innerHTML = `
                <div class="report-header">
                    <div>
                        <span class="report-eyebrow">INFORMATIONS EXTRAITES AUTOMATIQUEMENT</span>
                        <h3>${escapeHTML(info.model || info.brand || "Téléphone détecté")}</h3>
                        <p>Toutes les informations trouvées ont été pré-remplies automatiquement ci-dessous.</p>
                    </div>
                    <span class="status-pill status-success">${sourceLabel}</span>
                </div>

                <div class="info-grid">
                    <div class="info-card"><span>Marque</span><strong>${escapeHTML(info.brand || "Non détectée")}</strong></div>
                    <div class="info-card"><span>Modèle</span><strong>${escapeHTML(info.model || "Non détecté")}</strong></div>
                    <div class="info-card"><span>Prix annoncé</span><strong>${info.price_dh ? formatNumber(info.price_dh) + " DH" : "Non détecté"}</strong></div>
                    <div class="info-card"><span>Stockage</span><strong>${info.storage_gb ? escapeHTML(info.storage_gb) + " Go" : "Non détecté"}</strong></div>
                    <div class="info-card"><span>Batterie</span><strong>${info.battery ? escapeHTML(info.battery) + " %" : "Non mentionnée"}</strong></div>
                    <div class="info-card"><span>État (auto-détecté)</span><strong>${escapeHTML(info.condition || "Auto / Non précisé")}</strong></div>
                </div>

                <div class="next-step-message">
                    <strong>Vérifiez puis lancez le calcul du pourcentage d'arnaque</strong>
                    <p>Ajustez si nécessaire les champs pré-remplis ci-dessous puis cliquez sur « Calculer le pourcentage d'arnaque ».</p>
                </div>

                <details class="ocr-details">
                    <summary>Consulter le texte brut lu par l'IA</summary>
                    <pre>${escapeHTML(extractedText || "Aucun texte détecté.")}</pre>
                </details>
            `;

            document.getElementById("brand_manual").value = info.brand || "";
            document.getElementById("model_manual").value = info.model || "";
            document.getElementById("storage_gb_manual").value = info.storage_gb ?? "";
            document.getElementById("price_dh_manual").value = info.price_dh ?? "";
            document.getElementById("battery_manual").value = info.battery ?? "";
            document.getElementById("ram_gb").value = info.ram_gb ?? "";
            document.getElementById("age_years").value = info.age_years ?? "";

            if (info.brand) document.getElementById("brand").value = info.brand;
            if (info.model) document.getElementById("model").value = info.model;
            if (info.storage_gb) document.getElementById("storage").value = info.storage_gb;
            if (info.price_dh) document.getElementById("price").value = info.price_dh;
            if (info.battery) document.getElementById("battery").value = info.battery;
            if (info.ram_gb) document.getElementById("ram").value = info.ram_gb;
            if (info.age_years) document.getElementById("age").value = info.age_years;

            resultSection.hidden = false;
            manualInfoSection.hidden = false;
            setMessage(formMessage, "Informations extraites et pré-remplies !", "success");
            resultSection.scrollIntoView({ behavior: "smooth" });
        } catch (error) {
            setMessage(formMessage, error.message, "error");
        }
    });
}

function displayAnalysis(result, phoneData) {
    const ml = result.result || {};
    const price = result.price_analysis || {};
    const diag = result.global_diagnosis || {};

    try {
        sessionStorage.setItem("fakemarket_last_analysis", JSON.stringify({
            phone_data: phoneData,
            price_analysis: price,
            global_diagnosis: diag
        }));
    } catch (e) {}

    const scamPct = diag.scam_percentage !== undefined && diag.scam_percentage !== null
        ? Math.max(0, Math.min(100, Number(diag.scam_percentage)))
        : 15;

    const mlScore = ml.score !== null && ml.score !== undefined
        ? Math.max(0, Math.min(100, Number(ml.score)))
        : null;

    let globalRiskLabel = diag.risk_label || "FAIBLE";
    let globalRiskClass = "global-risk-normal";
    let globalRiskColor = "#36c98b";
    let diagnosisClass = "diagnosis-success";
    let diagnosisIcon = "✓";

    if (scamPct >= 70) {
        globalRiskClass = "global-risk-high";
        globalRiskColor = "#ed6868";
        diagnosisClass = "diagnosis-danger";
        diagnosisIcon = "!";
    } else if (scamPct >= 35) {
        globalRiskClass = "global-risk-medium";
        globalRiskColor = "#f0a43a";
        diagnosisClass = "diagnosis-warning";
        diagnosisIcon = "!";
    }

    const priceStatus = String(price.status || "unknown").toLowerCase();
    const isCriticalPrice = price.is_extremely_low === true || price.alert_level === "critical";

    const priceLabel = isCriticalPrice
        ? "Alerte critique"
        : priceStatus === "low"
            ? "Prix bas"
            : priceStatus === "high"
                ? "Prix élevé"
                : priceStatus === "normal"
                    ? "Prix normal"
                    : priceStatus === "model_unknown"
                        ? "Modèle non référencé"
                        : "Indisponible";

    const priceClass = isCriticalPrice || priceStatus === "low"
        ? "status-danger"
        : priceStatus === "high" || priceStatus === "model_unknown"
            ? "status-warning"
            : priceStatus === "normal"
                ? "status-success"
                : "status-neutral";

    const range = price.price_range || {};
    const rangeText = range.min !== undefined && range.max !== undefined
        ? `${formatNumber(range.min)} – ${formatNumber(range.max)} DH`
        : "Non disponible";

    const reasons = Array.isArray(diag.reasons) ? diag.reasons : [];
    const reasonsHTML = reasons.length
        ? `<ul class="reasons-list">${reasons.map(r => `<li>${escapeHTML(r)}</li>`).join("")}</ul>`
        : "";

    const chartColor = mlScore !== null && mlScore >= 50 ? "#ed6868" : "#36c98b";
    const chartHTML = mlScore !== null
        ? `
            <div class="risk-chart" style="background: conic-gradient(${chartColor} ${mlScore}%, #34343e ${mlScore}% 100%)">
                <div class="risk-chart-inner">
                    <strong>${formatNumber(mlScore)}%</strong>
                    <span>Score IA</span>
                </div>
            </div>
        `
        : `<div class="risk-chart" style="background: #34343e"><div class="risk-chart-inner"><strong>—</strong><span>Indisponible</span></div></div>`;

    resultContent.innerHTML = `
        <div class="report-header">
            <div>
                <span class="report-eyebrow">FAKEMARKET AI / RAPPORT D'ARNAQUE</span>
                <h3>${escapeHTML(phoneData.model || phoneData.brand || "Téléphone analysé")}</h3>
                <p>
                    ${phoneData.storage_gb ? escapeHTML(phoneData.storage_gb) + " Go · " : ""}
                    ${formatNumber(phoneData.price_dh)} DH
                    ${phoneData.battery ? " · Batterie " + escapeHTML(phoneData.battery) + "%" : ""}
                </p>
            </div>
            <span class="status-pill ${globalRiskClass}">RISQUE ${escapeHTML(globalRiskLabel)} (${scamPct}%)</span>
        </div>

        <div class="global-risk-panel ${globalRiskClass}">
            <div class="global-risk-content">
                <span class="card-eyebrow">POURCENTAGE D'ARNAQUE ESTIMÉ</span>
                <div class="global-risk-number">${scamPct}%</div>
                <span class="global-risk-label">RISQUE ${escapeHTML(globalRiskLabel)}</span>
                <p>${escapeHTML(diag.message || "")}</p>
                ${reasonsHTML}
            </div>
            <div class="global-risk-bar">
                <div class="global-risk-progress" style="width: ${scamPct}%; background: ${globalRiskColor};"></div>
            </div>
        </div>

        <div class="risk-panel">
            <div class="risk-chart-area">${chartHTML}</div>
            <div class="risk-description">
                <span class="card-eyebrow">ÉVALUATION INTELLIGENCE ARTIFICIELLE</span>
                <h4>${escapeHTML(ml.level || "Prédiction IA")}</h4>
                <p>${escapeHTML(ml.explanation || "")}</p>
            </div>
        </div>

        <div class="report-section-title">
            <span>01</span>
            <div>
                <h3>Analyse comparative du prix</h3>
                <p>Comparaison avec le marché marocain</p>
            </div>
        </div>

        <div class="price-status-row">
            <div>
                <span class="card-eyebrow">STATUT DU PRIX</span>
                <strong>${escapeHTML(price.message || "Analyse du prix indisponible.")}</strong>
            </div>
            <span class="status-pill ${priceClass}">${escapeHTML(priceLabel)}</span>
        </div>

        <div class="price-grid" style="margin-top: 16px;">
            <div class="price-card"><span>Prix annoncé</span><strong>${formatNumber(price.advertised_price ?? phoneData.price_dh)} DH</strong></div>
            <div class="price-card"><span>Prix médian du marché</span><strong>${price.reference_price ? formatNumber(price.reference_price) + " DH" : "Non disponible"}</strong></div>
            <div class="price-card"><span>Rapport au marché</span><strong>${price.price_ratio ? formatNumber(price.price_ratio) + " %" : "—"}</strong></div>
        </div>

        <div class="comparison-details">
            <div><span>Fourchette centrale</span><strong>${escapeHTML(rangeText)}</strong></div>
            <div><span>Niveau de comparaison</span><strong>${escapeHTML(price.comparison_level || "Non précisé")}</strong></div>
            <div><span>Fiabilité (${formatNumber(price.sample_count)} annonces)</span><strong>${escapeHTML(price.reliability || "Non précisée")}</strong></div>
        </div>

        <div class="global-diagnosis ${diagnosisClass}" style="margin-top: 22px; justify-content: space-between; align-items: center; flex-wrap: wrap;">
            <div style="display:flex; gap:16px; align-items:flex-start;">
                <div class="diagnosis-icon">${diagnosisIcon}</div>
                <div>
                    <span class="card-eyebrow">DES QUESTIONS SUR CETTE ANNONCE ?</span>
                    <h3>Discutez-en avec le Chatbot FakeMarket AI</h3>
                    <p>Le Chatbot connaît déjà cette analyse et peut vous expliquer ce résultat en détail.</p>
                </div>
            </div>
            <a href="/chatbot" class="btn primary-btn">Ouvrir le Chatbot IA →</a>
        </div>
    `;
}

async function runPhoneAnalysis(phoneData, messageEl) {
    setMessage(messageEl, "Calcul du pourcentage d'arnaque en cours...");
    try {
        const response = await fetch("/analyze-phone", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(phoneData)
        });
        const result = await response.json();
        if (!response.ok || !result.success) {
            throw new Error(result.message || "Erreur pendant l'analyse.");
        }
        displayAnalysis(result, phoneData);
        manualInfoSection.hidden = true;
        resultSection.hidden = false;
        setMessage(messageEl, "Analyse terminée avec succès.", "success");
        resultSection.scrollIntoView({ behavior: "smooth" });
    } catch (error) {
        setMessage(messageEl, error.message || "Une erreur est survenue.", "error");
    }
}

if (completeInfoForm) {
    completeInfoForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        const sellerAge = document.getElementById("seller_age_months").value;
        const reviews = document.getElementById("seller_reviews").value;
        const verified = document.getElementById("contact_verified").value;

        const phoneData = {
            brand: document.getElementById("brand_manual").value,
            model: document.getElementById("model_manual").value.trim() || null,
            storage_gb: document.getElementById("storage_gb_manual").value === "" ? null : Number(document.getElementById("storage_gb_manual").value),
            ram_gb: document.getElementById("ram_gb").value === "" ? null : Number(document.getElementById("ram_gb").value),
            age_years: document.getElementById("age_years").value === "" ? null : Number(document.getElementById("age_years").value),
            condition: (extractedProductInfo && extractedProductInfo.condition) || null,
            battery: document.getElementById("battery_manual").value === "" ? null : Number(document.getElementById("battery_manual").value),
            price_dh: document.getElementById("price_dh_manual").value === "" ? null : Number(document.getElementById("price_dh_manual").value),
            seller_age_months: sellerAge === "unknown" ? null : Number(sellerAge),
            seller_reviews: reviews === "unknown" ? null : Number(reviews),
            contact_verified: verified === "unknown" ? null : Number(verified)
        };
        await runPhoneAnalysis(phoneData, formMessage);
    });
}

if (phoneForm) {
    phoneForm.addEventListener("submit", async function (event) {
        event.preventDefault();
        const sellerAge = document.getElementById("sellerAge").value;
        const reviews = document.getElementById("reviews").value;
        const verified = document.getElementById("verified").value;

        const phoneData = {
            brand: document.getElementById("brand").value,
            model: document.getElementById("model").value.trim() || null,
            storage_gb: document.getElementById("storage").value === "" ? null : Number(document.getElementById("storage").value),
            ram_gb: document.getElementById("ram").value === "" ? null : Number(document.getElementById("ram").value),
            age_years: document.getElementById("age").value === "" ? null : Number(document.getElementById("age").value),
            condition: null,
            battery: document.getElementById("battery").value === "" ? null : Number(document.getElementById("battery").value),
            price_dh: document.getElementById("price").value === "" ? null : Number(document.getElementById("price").value),
            seller_age_months: sellerAge === "" ? null : Number(sellerAge),
            seller_reviews: reviews === "" ? null : Number(reviews),
            contact_verified: verified === "unknown" ? null : Number(verified)
        };
        await runPhoneAnalysis(phoneData, phoneMessage);
    });
}
