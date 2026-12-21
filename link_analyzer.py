import ipaddress
import json
import socket
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from extract_info import convert_price, extract_product_info

MAX_PAGE_SIZE = 2 * 1024 * 1024
MAX_REDIRECTS = 5
TIMEOUT = 12

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)


class LinkAnalysisError(Exception):
    """Erreur contrôlée pendant la récupération d'une annonce."""


def validate_public_url(url):
    """Vérifie que l'URL est HTTP/HTTPS publique (protection SSRF)."""
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            raise LinkAnalysisError("Seuls les liens HTTP et HTTPS sont acceptés.")
        if not parsed.hostname:
            raise LinkAnalysisError("Le lien fourni est invalide.")
        if parsed.username or parsed.password:
            raise LinkAnalysisError("Les liens contenant des identifiants sont refusés.")
        if parsed.port not in (None, 80, 443):
            raise LinkAnalysisError("Ce port n'est pas autorisé.")

        hostname = parsed.hostname.lower().rstrip(".")
        if hostname in ("localhost", "localhost.localdomain") or hostname.endswith(
            (".local", ".internal", ".localhost")
        ):
            raise LinkAnalysisError("Les adresses locales ne sont pas autorisées.")

        try:
            ip = ipaddress.ip_address(hostname)
            if not ip.is_global:
                raise LinkAnalysisError("Les adresses IP privées ne sont pas autorisées.")
        except ValueError:
            pass

        try:
            addresses = socket.getaddrinfo(
                hostname,
                parsed.port or (443 if parsed.scheme == "https" else 80),
                type=socket.SOCK_STREAM,
            )
        except socket.gaierror:
            raise LinkAnalysisError("Impossible de trouver ce site.")

        if not addresses:
            raise LinkAnalysisError("Impossible de trouver ce site.")

        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])
            if not ip.is_global:
                raise LinkAnalysisError("Le site pointe vers une adresse non publique.")

        return url
    except ValueError:
        raise LinkAnalysisError("Le lien fourni est invalide.")


def download_public_page(url):
    """Télécharge une page HTML publique avec contrôle des redirections."""
    session = requests.Session()
    session.trust_env = False
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "fr-FR,fr;q=0.9,en;q=0.8",
    }

    current_url = url
    try:
        for redirect_number in range(MAX_REDIRECTS + 1):
            validate_public_url(current_url)
            response = session.get(
                current_url,
                headers=headers,
                timeout=TIMEOUT,
                allow_redirects=False,
                stream=True,
            )

            if response.is_redirect or response.is_permanent_redirect:
                location = response.headers.get("Location")
                response.close()
                if not location:
                    raise LinkAnalysisError("Redirection invalide renvoyée par le site.")
                if redirect_number == MAX_REDIRECTS:
                    raise LinkAnalysisError("Le site effectue trop de redirections.")
                current_url = urljoin(current_url, location)
                continue

            if response.status_code != 200:
                status = response.status_code
                response.close()
                raise LinkAnalysisError(
                    f"Le site n'a pas permis de récupérer l'annonce (HTTP {status})."
                )

            content_type = response.headers.get("Content-Type", "").lower()
            if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
                response.close()
                raise LinkAnalysisError("Le lien ne mène pas vers une page HTML d'annonce.")

            content = bytearray()
            try:
                for chunk in response.iter_content(chunk_size=65536):
                    if not chunk:
                        continue
                    content.extend(chunk)
                    if len(content) > MAX_PAGE_SIZE:
                        raise LinkAnalysisError("La page dépasse la taille maximale autorisée.")
            finally:
                response.close()

            return bytes(content), current_url

        raise LinkAnalysisError("Impossible de récupérer cette page.")
    except requests.Timeout:
        raise LinkAnalysisError("Le site met trop de temps à répondre.")
    except requests.RequestException:
        raise LinkAnalysisError("Impossible de communiquer avec ce site.")
    finally:
        session.close()


def walk_json(data):
    if isinstance(data, dict):
        yield data
        for v in data.values():
            yield from walk_json(v)
    elif isinstance(data, list):
        for item in data:
            yield from walk_json(item)


def extract_structured_data(soup):
    """Extrait les données JSON-LD (Product / Offer) si présentes."""
    product_data = {}
    offer_data = {}
    for script in soup.find_all("script", type="application/ld+json"):
        raw = script.string or script.get_text()
        try:
            data = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            continue
        for item in walk_json(data):
            item_type = item.get("@type", [])
            if isinstance(item_type, str):
                item_type = [item_type]
            if "Product" in item_type and not product_data:
                product_data = item
            if "Offer" in item_type and not offer_data:
                offer_data = item

    if not offer_data and product_data:
        offers = product_data.get("offers", [])
        if isinstance(offers, dict):
            offer_data = offers
        elif isinstance(offers, list) and offers and isinstance(offers[0], dict):
            offer_data = offers[0]

    return product_data, offer_data


def extract_metadata(soup, url):
    title = None
    description = None
    image_url = None

    og_title = soup.find("meta", property="og:title")
    if og_title and og_title.get("content"):
        title = og_title["content"].strip()
    elif soup.title:
        title = soup.title.get_text(strip=True)

    og_desc = soup.find("meta", property="og:description")
    if og_desc and og_desc.get("content"):
        description = og_desc["content"].strip()
    else:
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc and meta_desc.get("content"):
            description = meta_desc["content"].strip()

    og_img = soup.find("meta", property="og:image")
    if og_img and og_img.get("content"):
        image_url = urljoin(url, og_img["content"].strip())

    return {"title": title or "", "description": description or "", "image_url": image_url}


def analyze_listing_url(url):
    """Récupérer une annonce publique et extraire toutes les informations du téléphone."""
    page_content, final_url = download_public_page(url)
    soup = BeautifulSoup(page_content, "html.parser")

    metadata = extract_metadata(soup, final_url)
    product_data, offer_data = extract_structured_data(soup)

    title = product_data.get("name") or metadata.get("title") or ""
    description = product_data.get("description") or metadata.get("description") or ""

    # Texte visible principal (limité à 4000 caractères pour éviter le bruit)
    for tag in soup(["script", "style", "noscript", "nav", "footer", "header"]):
        tag.decompose()
    body_snippet = " ".join(soup.get_text(separator=" ").split())[:4000]

    extracted_text = (
        f"Titre : {title}\n"
        f"Description : {description}\n"
        f"Extrait page : {body_snippet}"
    )

    product_info = extract_product_info(extracted_text)

    # Compléter avec JSON-LD si un prix ou état structuré existe
    if product_info["price_dh"] is None and offer_data.get("price") is not None:
        product_info["price_dh"] = convert_price(offer_data.get("price"))

    if product_info["condition"] is None and offer_data.get("itemCondition"):
        cond_raw = str(offer_data.get("itemCondition")).lower()
        if "new" in cond_raw:
            product_info["condition"] = "Neuf"
        elif "used" in cond_raw or "refurbished" in cond_raw:
            product_info["condition"] = "Occasion"

    return {
        "title": title,
        "description": description,
        "brand": product_info.get("brand"),
        "model": product_info.get("model"),
        "storage_gb": product_info.get("storage_gb"),
        "ram_gb": product_info.get("ram_gb"),
        "price_dh": product_info.get("price_dh"),
        "condition": product_info.get("condition"),
        "battery": product_info.get("battery"),
        "age_years": product_info.get("age_years"),
        "image_url": metadata.get("image_url"),
        "source_url": final_url,
        "extracted_text": f"Titre : {title}\nDescription : {description}".strip(),
    }
