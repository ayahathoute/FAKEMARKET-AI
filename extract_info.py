import os
import re
import shutil
import unicodedata

try:
    import pytesseract
    from PIL import Image, ImageEnhance, ImageOps

    windows_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if os.path.exists(windows_path):
        pytesseract.pytesseract.tesseract_cmd = windows_path
    else:
        found = shutil.which("tesseract")
        if found:
            pytesseract.pytesseract.tesseract_cmd = found
except ImportError:
    pytesseract = None


def normalize_text(text):
    """Nettoyer et normaliser le texte."""
    text = unicodedata.normalize("NFKC", str(text or ""))
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_from_image(image_path):
    """Lire le texte d'une annonce depuis une image avec Tesseract."""
    if pytesseract is None:
        raise RuntimeError("pytesseract ou Pillow n'est pas installé.")

    try:
        with Image.open(image_path) as original:
            image = ImageOps.exif_transpose(original)
            image = ImageOps.grayscale(image)
            image = ImageOps.autocontrast(image)
            image = ImageEnhance.Contrast(image).enhance(1.5)

            width, height = image.size
            if width < 1200:
                image = image.resize((width * 2, height * 2))

            try:
                text = pytesseract.image_to_string(
                    image, lang="fra+eng", config="--psm 6"
                )
            except pytesseract.TesseractError:
                text = pytesseract.image_to_string(image, config="--psm 6")

        return normalize_text(text)
    except Exception as error:
        raise RuntimeError(f"Erreur pendant la lecture de l'image : {error}") from error


def convert_price(value):
    """Convertir un prix texte en nombre (DH)."""
    value = str(value).strip()
    value = value.replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    if not value:
        return None

    if "." in value and "," in value:
        if value.rfind(",") > value.rfind("."):
            value = value.replace(".", "").replace(",", ".")
        else:
            value = value.replace(",", "")
    elif "." in value or "," in value:
        sep = "." if "." in value else ","
        parts = value.split(sep)
        if len(parts) == 2 and len(parts[1]) == 3:
            value = "".join(parts)
        elif len(parts) == 2:
            value = parts[0] + "." + parts[1]
        else:
            value = "".join(parts)

    try:
        amount = float(value)
        if 100 <= amount <= 200000:
            return round(amount, 2)
    except ValueError:
        pass
    return None


def extract_iphone_model(text):
    """Reconnaître les modèles et variantes d'iPhone."""
    pattern = (
        r"\biPhone\s*"
        r"("
        r"\d{1,2}\s*(?:Pro\s*Max|Pro|Plus|Mini|Air|e)?"
        r"|SE\s*(?:\(\s*(?:2020|2022)\s*\)|2020|2022|1|2|3)?"
        r"|XS\s*Max|XS|XR|X"
        r"|8\s*Plus|8|7\s*Plus|7|6s\s*Plus|6s|6\s*Plus|6|5s|5c|5|4s|4"
        r")\b"
    )
    match = re.search(pattern, text, re.IGNORECASE)
    if not match:
        return None

    model = re.sub(r"\s+", " ", match.group(1)).strip()
    ml = model.lower()
    if ml.startswith("se"):
        if "2022" in ml or ml.endswith("3"):
            return "iPhone SE (2022)"
        if "2020" in ml or ml.endswith("2"):
            return "iPhone SE (2020)"
        if ml.endswith("1"):
            return "iPhone SE (1ère génération)"
        return "iPhone SE"

    old_map = {"xs max": "iPhone XS Max", "xs": "iPhone XS", "xr": "iPhone XR", "x": "iPhone X"}
    if ml in old_map:
        return old_map[ml]

    mapping = {"pro": "Pro", "max": "Max", "plus": "Plus", "mini": "Mini", "air": "Air", "e": "e"}
    words = [mapping.get(w.lower(), w) for w in model.split()]
    return "iPhone " + " ".join(words)


def extract_product_info(text):
    """Extraire marque, modèle, stockage, RAM, prix, batterie, état et âge."""
    text = normalize_text(text)

    info = {
        "brand": None,
        "model": None,
        "storage_gb": None,
        "ram_gb": None,
        "price_dh": None,
        "condition": None,
        "battery": None,
        "age_years": None,
    }

    # Marque & Modèle
    iphone_model = extract_iphone_model(text)
    if iphone_model:
        info["brand"] = "Apple"
        info["model"] = iphone_model

    if info["brand"] is None:
        samsung_pattern = (
            r"\bGalaxy\s+"
            r"(S\d+(?:\s*(?:Ultra|FE|Plus))?"
            r"|A\d+(?:\s*(?:5G|Plus))?"
            r"|Z\s*(?:Fold|Flip)\s*\d+"
            r"|Note\s*\d+(?:\s*(?:Ultra|Plus))?)"
        )
        m = re.search(samsung_pattern, text, re.IGNORECASE)
        if m:
            info["brand"] = "Samsung"
            info["model"] = "Galaxy " + re.sub(r"\s+", " ", m.group(1)).strip()

    if info["brand"] is None:
        xiaomi_pattern = (
            r"\b("
            r"Redmi\s+(?:Note\s+\d+[A-Za-z]?(?:\s+Pro(?:\s+Plus)?)?|[A-Za-z0-9]+)"
            r"|Poco\s+[A-Za-z0-9]+(?:\s+Pro)?"
            r"|Xiaomi\s+\d+(?:\s*(?:Pro|Ultra|T))?"
            r")\b"
        )
        m = re.search(xiaomi_pattern, text, re.IGNORECASE)
        if m:
            info["brand"] = "Xiaomi"
            info["model"] = re.sub(r"\s+", " ", m.group(1)).strip()

    if info["brand"] is None:
        m = re.search(
            r"\bPixel\s+(\d+[A-Za-z]?(?:\s+Pro(?:\s+XL)?|\s+XL|\s+Fold)?)\b",
            text, re.IGNORECASE
        )
        if m:
            info["brand"] = "Google"
            info["model"] = "Pixel " + re.sub(r"\s+", " ", m.group(1)).strip()

    if info["brand"] is None:
        m = re.search(
            r"\bOnePlus\s+(\d+[A-Za-z]?(?:\s+Pro)?(?:\s+Plus)?(?:\s+R)?)\b",
            text, re.IGNORECASE
        )
        if m:
            info["brand"] = "OnePlus"
            info["model"] = "OnePlus " + re.sub(r"\s+", " ", m.group(1)).strip()

    if info["brand"] is None:
        brands = {
            "Apple": r"\bApple\b",
            "Samsung": r"\bSamsung\b",
            "Xiaomi": r"\bXiaomi\b|\bRedmi\b|\bPoco\b",
            "Google": r"\bGoogle\b",
            "OnePlus": r"\bOnePlus\b",
        }
        for brand, pattern in brands.items():
            if re.search(pattern, text, re.IGNORECASE):
                info["brand"] = brand
                break

    # RAM & Stockage format combiné (ex: 8/256 Go)
    combo = re.search(
        r"\b(2|3|4|6|8|12|16)\s*(?:Go|GB)?\s*/\s*(32|64|128|256|512|1024)\s*(?:Go|GB)?\b",
        text, re.IGNORECASE
    )
    if combo:
        info["ram_gb"] = int(combo.group(1))
        info["storage_gb"] = int(combo.group(2))

    # RAM explicite
    if info["ram_gb"] is None:
        ram_match = re.search(
            r"(?:\b(2|3|4|6|8|12|16)\s*(?:Go|GB)\s*(?:de\s+)?RAM\b"
            r"|\bRAM\s*[:\-]?\s*(2|3|4|6|8|12|16)\s*(?:Go|GB)?\b)",
            text, re.IGNORECASE
        )
        if ram_match:
            info["ram_gb"] = int(ram_match.group(1) or ram_match.group(2))

    # Stockage
    if info["storage_gb"] is None:
        tb_match = re.search(r"\b(1|2)\s*(?:To|TB)\b", text, re.IGNORECASE)
        if tb_match:
            info["storage_gb"] = int(tb_match.group(1)) * 1024
        else:
            st = re.search(
                r"\b(16|32|64|128|256|512|1024)\s*(?:Go|GB|G)\b",
                text, re.IGNORECASE
            )
            if st:
                info["storage_gb"] = int(st.group(1))

    # Prix (DH, DHS, MAD, dirham, dirhams)
    price_pattern = (
        r"(?<!\d)"
        r"(\d{1,3}(?:[ .,\u00a0\u202f]\d{3})+(?:[,.]\d{1,2})?"
        r"|\d+(?:[,.]\d{1,2})?)"
        r"\s*(?:DH|DHS|MAD|dirhams?|dhs?)\b"
    )
    for match in re.finditer(price_pattern, text, re.IGNORECASE):
        amount = convert_price(match.group(1))
        if amount is not None:
            info["price_dh"] = amount
            break

    if info["price_dh"] is None:
        fallback = re.search(
            r"\b(?:prix|price|tarif)\s*[:\-]?\s*(\d{3,6}(?:[ .,]\d{3})?)\b",
            text, re.IGNORECASE
        )
        if fallback:
            info["price_dh"] = convert_price(fallback.group(1))

    # État (détecté automatiquement)
    if re.search(
        r"\b(neuf|neuve|scell[ée]|cachet[ée]|sous\s+blister|jamais\s+utilis[ée]|brand\s+new)\b",
        text, re.IGNORECASE
    ):
        info["condition"] = "Neuf"
    elif re.search(
        r"\b(comme\s+neuf|excellent(?:\s+[ée]tat)?|tr[èe]s\s+bon\s+[ée]tat|[ée]tat\s+neuf|impeccable)\b",
        text, re.IGNORECASE
    ):
        info["condition"] = "Excellent"
    elif re.search(r"\b(bon\s+[ée]tat|good\s+condition|propre)\b", text, re.IGNORECASE):
        info["condition"] = "Good"
    elif re.search(
        r"\b(occasion|utilis[ée]|usag[ée]|seconde\s+main|second\s+hand|used)\b",
        text, re.IGNORECASE
    ):
        info["condition"] = "Occasion"
    elif re.search(r"\b(moyen|[ée]tat\s+moyen|rayures|fissur[ée]|fair)\b", text, re.IGNORECASE):
        info["condition"] = "Fair"

    # Batterie
    for pat in [
        r"(?:sant[ée]|capacit[ée]|[ée]tat|health)?\s*(?:de\s+)?(?:batterie|battery|bat|bh)\s*[:\-]?\s*(\d{2,3})\s*%",
        r"(\d{2,3})\s*%\s*(?:de\s+)?(?:batterie|battery|bh)\b",
    ]:
        bm = re.search(pat, text, re.IGNORECASE)
        if bm:
            val = int(bm.group(1))
            if 1 <= val <= 100:
                info["battery"] = val
                break

    # Âge du téléphone
    age_match = re.search(
        r"\b(?:utilis[ée]\s+(?:pendant\s+)?|achet[ée]\s+il\s+y\s+a\s+|[âa]ge\s*[:\-]?\s*)(\d+(?:[.,]\d+)?)\s*(ans?|mois)\b",
        text, re.IGNORECASE
    )
    if age_match:
        val = float(age_match.group(1).replace(",", "."))
        unit = age_match.group(2).lower()
        info["age_years"] = round(val / 12.0, 1) if "mois" in unit else round(val, 1)

    return info
