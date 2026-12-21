from extract_info import extract_from_image, extract_product_info
from predict import analyze_phone
from price_analysis import analyze_price


def analyze_phone_ad(image_path=None, text=None, extra_data=None):
    if image_path:
        extracted_text = extract_from_image(image_path)
    elif text:
        extracted_text = text
    else:
        return {"success": False, "message": "Veuillez fournir une image ou un texte."}

    product_info = extract_product_info(extracted_text)
    if extra_data:
        for k, v in extra_data.items():
            if v is not None and v != "":
                product_info[k] = v

    ml_result = analyze_phone(product_info)
    price_result = None
    if product_info.get("brand") and product_info.get("price_dh") is not None:
        price_result = analyze_price(
            brand=product_info.get("brand"),
            model=product_info.get("model"),
            storage_gb=product_info.get("storage_gb"),
            condition=product_info.get("condition"),
            price=product_info.get("price_dh"),
        )

    return {
        "success": True,
        "product_info": product_info,
        "ml_analysis": ml_result,
        "price_analysis": price_result,
        "extracted_text": extracted_text,
    }
