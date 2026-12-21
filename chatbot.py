import re
from extract_info import extract_product_info
from price_analysis import analyze_price


def answer_user_question(message, context=None):
    """Assistant intelligent FakeMarket AI pour répondre aux questions sur :
    - L'annonce actuellement analysée (pourquoi suspect / non suspect, score, prix)
    - N'importe quel téléphone cité librement (ex: iPhone 17 à 7000 DH, iPhone 13 neuf à 4000 DH)
    - Les questions techniques (64 Go vs 128 Go, batterie, vérifications avant achat)
    - Les abonnements et l'utilisation de FakeMarket AI
    """
    text = (message or "").strip()
    lower = text.lower()
    context = context or {}

    if not text:
        return "Posez-moi une question sur un téléphone, un prix du marché ou votre dernière analyse !"

    if re.fullmatch(r"(bonjour|salut|salam|hello|hi|coucou|bonsoir)[!?.\s]*", lower):
        return (
            "Bonjour ! Je suis l'assistant FakeMarket AI. Vous pouvez me demander :\n"
            "• « Un iPhone 17 à 7000 DH, est-ce une arnaque ? »\n"
            "• « Pourquoi mon annonce analysée est suspecte (ou fiable) ? »\n"
            "• « Vaut-il mieux 64 Go ou 128 Go ? »\n"
            "• « Quelles vérifications faire avant d'acheter un téléphone ? »"
        )

    extracted = extract_product_info(text)
    if extracted.get("brand") and extracted.get("price_dh"):
        price_res = analyze_price(
            brand=extracted["brand"],
            price=extracted["price_dh"],
            model=extracted.get("model"),
            storage_gb=extracted.get("storage_gb"),
            condition=extracted.get("condition"),
        )
        phone_label = extracted.get("model") or extracted["brand"]
        if extracted.get("storage_gb"):
            phone_label += f" ({extracted['storage_gb']} Go)"
        if extracted.get("condition"):
            phone_label += f" - {extracted['condition']}"

        status = price_res.get("status")
        ref = price_res.get("reference_price")
        ratio = price_res.get("price_ratio")

        if status == "model_unknown":
            return (
                f"⚠️ Le modèle {phone_label} n'est pas encore présent dans notre base de prix marocaine. "
                f"Je préfère ne pas vous donner un faux tarif de référence. Comparez toujours "
                f"les {extracted['price_dh']:.0f} DH annoncés au prix officiel neuf : si l'écart dépasse "
                f"30 à 40 % sur un appareil récent ou annoncé « Neuf », le risque d'arnaque est très élevé."
            )

        if ref is not None and ratio is not None:
            if status == "low" and price_res.get("is_extremely_low"):
                verdict = (
                    f"🚨 Très fort risque d'arnaque ! Un {phone_label} à {extracted['price_dh']:.0f} DH "
                    f"représente seulement {ratio:.0f} % du prix médian du marché marocain (~{ref:.0f} DH). "
                    f"À ce tarif, il s'agit très probablement d'une fausse annonce, d'une contrefaçon ou d'un téléphone bloqué."
                )
            elif status == "low":
                verdict = (
                    f"⚠️ Prix suspect / anormalement bas ! {extracted['price_dh']:.0f} DH pour un {phone_label} "
                    f"représente seulement {ratio:.0f} % du prix médian du marché (~{ref:.0f} DH). "
                    f"Méfiez-vous : ne payez jamais d'avance, exigez une remise en main propre, la facture et vérifiez l'IMEI."
                )
            elif status == "high":
                verdict = (
                    f"ℹ️ Pas une arnaque au prix bas, mais le tarif ({extracted['price_dh']:.0f} DH) "
                    f"est nettement supérieur au prix médian du marché (~{ref:.0f} DH, soit {ratio:.0f} %) "
                    f"pour un {phone_label}. Vous avez une bonne marge de négociation."
                )
            else:
                verdict = (
                    f"✅ Prix cohérent avec le marché marocain ! {extracted['price_dh']:.0f} DH pour un {phone_label} "
                    f"se situe dans la norme (prix médian de référence : ~{ref:.0f} DH, soit {ratio:.0f} %)."
                )

            if extracted.get("condition") == "Neuf" and ratio < 82:
                verdict += (
                    "\nAttention : un appareil annoncé « Neuf / scellé » nettement sous le prix du marché "
                    "est souvent un appareil reconditionné, volé ou une copie."
                )
            return verdict

    if any(k in lower for k in ["abonnement", "tarif", "plan", "pro", "business", "gratuit", "payer", "offre"]):
        return (
            "Voici les abonnements disponibles sur FakeMarket AI :\n"
            "• Gratuit (0 DH/mois) : jusqu'à 5 analyses par jour + accès au Chatbot IA.\n"
            "• Pro (49 DH/mois) : analyses illimitées, OCR avancé et alertes prioritaires.\n"
            "• Business (149 DH/mois) : idéal pour revendeurs et boutiques (multi-annonces & suivi).\n"
            "Vous pouvez gérer ou changer votre offre à tout moment depuis l'onglet « Abonnements »."
        )

    if re.search(r"\b(64|128|256|512)\s*(go|gb)\b", lower) or "stockage" in lower or "mémoire" in lower:
        return (
            "Comparaison des capacités de stockage :\n"
            "• 64 Go : suffisant uniquement pour un usage basique (appels, WhatsApp, réseaux sociaux). "
            "Il se remplit vite avec les photos/vidéos et les mises à jour.\n"
            "• 128 Go : le meilleur rapport qualité/prix pour la majorité des utilisateurs.\n"
            "• 256 Go et + : recommandé si vous filmez en 4K, jouez ou gardez votre téléphone plus de 3 ans.\n"
            "En occasion au Maroc, comptez généralement 300 à 800 DH d'écart entre deux paliers de stockage."
        )

    if "batterie" in lower or "battery" in lower or "bh" in lower:
        bat = (context.get("phone_data") or {}).get("battery")
        intro = f"La batterie détectée sur votre dernière annonce est de {bat} %.\n" if bat else ""
        return (
            f"{intro}Repères pour la santé de batterie d'un smartphone d'occasion :\n"
            "• 90 % à 100 % : excellent état (si l'appareil a 2-3 ans et affiche 100 %, vérifiez si la batterie a été remplacée).\n"
            "• 80 % à 89 % : état normal pour une occasion.\n"
            "• Moins de 80 % : batterie fatiguée, prévoyez un changement (300 à 700 DH) et négociez le prix."
        )

    if any(k in lower for k in ["pourquoi", "suspect", "arnaque", "risque", "score", "pourcentage", "fiable", "explique", "analyser"]):
        diag = context.get("global_diagnosis")
        price_res = context.get("price_analysis")
        phone = context.get("phone_data") or {}
        if diag:
            scam_pct = diag.get("scam_percentage")
            reasons = diag.get("reasons") or []
            model_txt = phone.get("model") or phone.get("brand") or "ce téléphone"
            price_txt = f" à {phone.get('price_dh')} DH" if phone.get("price_dh") else ""
            lines = [
                f"Pour {model_txt}{price_txt}, le risque d'arnaque estimé est de {scam_pct} % ({diag.get('risk_label', '')})."
            ]
            if reasons:
                lines.append("Raisons principales :")
                for r in reasons:
                    lines.append(f"• {r}")
            if price_res and price_res.get("reference_price"):
                lines.append(
                    f"Prix médian de référence : {price_res['reference_price']} DH "
                    f"(soit {price_res.get('price_ratio')} % du marché)."
                )
            return "\n".join(lines)

        return (
            "Vous n'avez pas encore lancé d'analyse dans cette session. "
            "Allez sur l'interface « Analyser » pour scanner une annonce, ou posez-moi directement "
            "une question avec le modèle et le prix (ex : « iPhone 17 à 7000 DH, c'est une arnaque ? »)."
        )

    if any(k in lower for k in ["conseil", "vérifier", "verifier", "acheter", "imei", "icloud", "précaution", "eviter", "éviter"]):
        return (
            "5 vérifications indispensables avant d'acheter un téléphone d'occasion :\n"
            "1. Ne payez jamais d'avance (ni acompte par virement / CashPlus) avant de voir l'appareil.\n"
            "2. Vérifiez le numéro IMEI (*#06#) et assurez-vous qu'il correspond à la boîte et la facture.\n"
            "3. Testez Face ID / Touch ID, caméras, micros, haut-parleurs, Wi-Fi et carte SIM.\n"
            "4. Vérifiez que le compte iCloud (Apple) ou Google FRP (Android) est bien déconnecté.\n"
            "5. Contrôlez la santé de la batterie et l'absence de message « Pièce inconnue » dans les réglages."
        )

    if extracted.get("brand"):
        phone_label = extracted.get("model") or extracted["brand"]
        return (
            f"J'ai bien identifié le {phone_label}. Indiquez aussi son prix en DH "
            f"(par exemple : « {phone_label} à 7000 DH, est-ce une arnaque ? ») "
            f"pour que je puisse le comparer immédiatement aux prix du marché marocain."
        )

    return (
        "Je peux vérifier un prix du marché, expliquer le score de risque de votre dernière annonce, "
        "comparer 64 Go vs 128 Go ou vous conseiller avant un achat. "
        "Essayez par exemple : « Un iPhone 17 à 7000 DH, c'est une arnaque ? »"
    )
