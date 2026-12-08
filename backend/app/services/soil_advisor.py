"""Soil & Nutrient Advisor strictly grounded in Soil Health Card criteria."""

from typing import Optional

SOIL_TEXT = {
    "missing_guidance": {
        "en": "Soil test required: Missing key measurements ({missing}). Accurate chemical fertilizer dosages cannot be safely calculated without a laboratory Soil Health Card report.",
        "hi": "मिट्टी परीक्षण आवश्यक: मुख्य मान ({missing}) उपलब्ध नहीं हैं। बिना प्रयोगशाला सॉइल हेल्थ कार्ड रिपोर्ट के रासायनिक खाद की मात्रा सुरक्षित रूप से तय नहीं की जा सकती।",
        "ml": "മണ്ണ് പരിശോധന ആവശ്യമാണ്: പ്രധാന അളവുകൾ ({missing}) ലഭ്യമല്ല. ലാബ് സോയിൽ ഹെൽത്ത് കാർഡ് റിപ്പോർട്ടില്ലാതെ രാസവളങ്ങളുടെ അളവ് നിർണ്ണയിക്കാനാവില്ല.",
    },
    "sample_collection": {
        "en": "Collect a composite soil sample (15 cm depth across 8–10 points in the field) and submit it to your nearest District Soil Testing Laboratory or Krishi Vigyan Kendra (KVK).",
        "hi": "खेत के 8–10 स्थानों से 15 सेमी गहराई से मिश्रित मिट्टी का नमूना लें और नजदीकी जिला मिट्टी परीक्षण प्रयोगशाला या कृषि विज्ञान केंद्र (KVK) में जमा करें।",
        "ml": "കൃഷിയിടത്തിലെ 8–10 ഭാഗങ്ങളിൽ നിന്ന് 15 സെ.മീ ആഴത്തിൽ മണ്ണ് ശേഖരിച്ച് ജില്ലാ മണ്ണ് പരിശോധനാ ലാബിലോ KVK-യിലോ നൽകുക.",
    },
    "general_organic": {
        "en": "General safe stewardship: Incorporate decomposed organic compost/FYM and maintain mulching while awaiting your Soil Health Card results.",
        "hi": "सामान्य सुरक्षित उपाय: सॉइल हेल्थ कार्ड रिपोर्ट आने तक सड़ी गोबर की खाद (FYM)/कंपोस्ट और मल्चिंग का उपयोग करें।",
        "ml": "പൊതുവായ സുരക്ഷിത മാർഗ്ഗം: പരിശോധനാ ഫലം വരുന്നത് വരെ അഴുകിയ ചാണകപ്പൊടിയോ കമ്പോസ്റ്റോ പുതയിടലോ ഉപയോഗിക്കുക.",
    },
    "acidic_strong": {
        "en": ("Strongly Acidic (pH {ph})", "Low pH acidity risk — Phosphorus fixation and Calcium/Magnesium unavailability likely.", "Consider agricultural lime/dolomite only after a laboratory lime-requirement test."),
        "hi": ("अत्यधिक अम्लीय (pH {ph})", "कम pH के कारण फास्फोरस बंधन और कैल्शियम/मैग्नीशियम की कमी हो सकती है।", "प्रयोगशाला में चूना-आवश्यकता परीक्षण के बाद ही कृषि चूना/डोलोमाइट डालें।"),
        "ml": ("കടുത്ത അമ്ലത്വം (pH {ph})", "കുറഞ്ഞ pH കാരണം ഫോസ്ഫറസ്, കാൽസ്യം, മഗ്നീഷ്യം ലഭ്യത കുറയാം.", "ലാബ് പരിശോധനയ്ക്ക് ശേഷം മാത്രം കുമ്മായം / ഡോളമൈറ്റ് പ്രയോഗിക്കുക."),
    },
    "acidic_slight": {
        "en": ("Slightly Acidic (pH {ph})", None, "Slightly acidic pH suits crops like pepper, rice, potato, and tea; monitor calcium availability."),
        "hi": ("हल्की अम्लीय (pH {ph})", None, "हल्की अम्लीय मिट्टी धान, काली मिर्च, आलू आदि के लिए उपयुक्त है; कैल्शियम की स्थिति पर ध्यान दें।"),
        "ml": ("നേരിയ അമ്ലത്വം (pH {ph})", None, "കുരുമുളക്, നെല്ല്, ഉരുളക്കിഴങ്ങ് തുടങ്ങിയ വിളകൾക്ക് ഈ pH അനുയോജ്യമാണ്; കാൽസ്യം നില നിരീക്ഷിക്കുക."),
    },
    "neutral": {
        "en": ("Neutral / Optimal (pH {ph})", None, "Soil pH is in the optimal range (6.5–7.5) for nutrient uptake across most Indian crops."),
        "hi": ("उदासीन / आदर्श (pH {ph})", None, "मिट्टी का pH अधिकांश भारतीय फसलों में पोषक तत्व अवशोषण के लिए आदर्श सीमा (6.5–7.5) में है।"),
        "ml": ("നിഷ്പക്ഷം / അനുയോജ്യം (pH {ph})", None, "മിക്ക ഇന്ത്യൻ വിളകൾക്കും പോഷകങ്ങൾ വലിച്ചെടുക്കാൻ ഏറ്റവും അനുയോജ്യമായ pH (6.5–7.5) ആണിത്."),
    },
    "alkaline_mod": {
        "en": ("Moderately Alkaline (pH {ph})", "Mild alkalinity — Zinc and Iron micronutrients may become less available.", "Incorporate organic manure/compost and green manure to help buffer alkalinity."),
        "hi": ("मध्यम क्षारीय (pH {ph})", "हल्की क्षारीयता से जिंक और आयरन सूक्ष्म पोषक तत्वों की उपलब्धता घट सकती है।", "क्षारीयता संतुलित करने के लिए गोबर खाद, कंपोस्ट और हरी खाद मिलाएं।"),
        "ml": ("മിതമായ ക്ഷാരത്വം (pH {ph})", "ക്ഷാരത്വം കാരണം സിങ്ക്, ഇരുമ്പ് തുടങ്ങിയ സൂക്ഷ്മപോഷകങ്ങളുടെ ലഭ്യത കുറയാം.", "ക്ഷാരത്വം കുറയ്ക്കാൻ ജൈവവളവും പച്ചിലവളവും ചേർക്കുക."),
    },
    "alkaline_strong": {
        "en": ("Strongly Alkaline / Sodic Risk (pH {ph})", "High alkalinity/sodicity — severe micronutrient lock-up and structural crusting risk.", "Obtain an Electrical Conductivity (EC) & Gypsum Requirement test before planting sensitive crops."),
        "hi": ("अत्यधिक क्षारीय / ऊसर जोखिम (pH {ph})", "उच्च क्षारीयता से सूक्ष्म पोषक अवरोध और मिट्टी की पपड़ी जमने का जोखिम बढ़ता है।", "संवेदनशील फसलों से पहले EC और जिप्सम आवश्यकता जांच कराएं।"),
        "ml": ("കടുത്ത ക്ഷാരത്വം (pH {ph})", "ഉയർന്ന ക്ഷാരത്വം കാരണം സൂക്ഷ്മപോഷകങ്ങൾ തടസ്സപ്പെടാൻ സാധ്യതയുണ്ട്.", "വിളയിറക്കുന്നതിന് മുമ്പ് EC, ജിപ്സം പരിശോധന നടത്തുക."),
    },
}


def analyze_soil_profile(
    soil_type: str,
    crop_target: Optional[str] = None,
    soil_ph: Optional[float] = None,
    nitrogen_kg_ha: Optional[float] = None,
    phosphorus_kg_ha: Optional[float] = None,
    potassium_kg_ha: Optional[float] = None,
    organic_carbon_pct: Optional[float] = None,
    language: str = "en",
) -> dict:
    """Assess soil condition across all 10 languages without inventing dosages when test data is missing."""
    from app.services.translation_service import (
        normalize_language_code,
        translate_from_english,
        translate_list_from_english,
    )

    req_lang = normalize_language_code(language)
    lang = req_lang if req_lang in ("en", "hi", "ml") else "en"
    measured_count = sum(
        val is not None
        for val in (soil_ph, nitrogen_kg_ha, phosphorus_kg_ha, potassium_kg_ha, organic_carbon_pct)
    )
    missing_fields = []
    if soil_ph is None:
        missing_fields.append("Soil pH")
    if nitrogen_kg_ha is None:
        missing_fields.append("Nitrogen (N)")
    if phosphorus_kg_ha is None:
        missing_fields.append("Phosphorus (P)")
    if potassium_kg_ha is None:
        missing_fields.append("Potassium (K)")

    soil_test_required = measured_count < 3
    deficiencies: list[str] = []
    guidance: list[str] = []

    if soil_test_required:
        guidance.append(SOIL_TEXT["missing_guidance"][lang].format(missing=", ".join(missing_fields)))
        guidance.append(SOIL_TEXT["sample_collection"][lang])

    ph_status = {"en": "Unmeasured", "hi": "pH अज्ञात", "ml": "pH അളന്നിട്ടില്ല"}[lang]
    if soil_ph is not None:
        if soil_ph < 5.5:
            key = "acidic_strong"
        elif soil_ph < 6.5:
            key = "acidic_slight"
        elif soil_ph <= 7.5:
            key = "neutral"
        elif soil_ph <= 8.5:
            key = "alkaline_mod"
        else:
            key = "alkaline_strong"
        st_lbl, def_lbl, gd_lbl = SOIL_TEXT[key][lang]
        ph_status = st_lbl.format(ph=soil_ph)
        if def_lbl:
            deficiencies.append(def_lbl)
        guidance.append(gd_lbl)

    if nitrogen_kg_ha is not None:
        if nitrogen_kg_ha < 280:
            deficiencies.append({
                "en": f"Low Available Nitrogen ({nitrogen_kg_ha} kg/ha < 280 kg/ha)",
                "hi": f"नाइट्रोजन की कमी ({nitrogen_kg_ha} kg/ha < 280 kg/ha)",
                "ml": f"നൈട്രജന്റെ കുറവ് ({nitrogen_kg_ha} kg/ha < 280 kg/ha)",
            }[lang])
            guidance.append({
                "en": "Split nitrogen applications across active growth stages; include legumes in rotation.",
                "hi": "नाइट्रोजन को सक्रिय विकास अवस्थाओं में विभाजित खुराक में दें और दलहन फसलें अपनाएं।",
                "ml": "നൈട്രജൻ വളർച്ചാ ഘട്ടങ്ങളിൽ പല തവണകളായി നൽകുകയും പയർവർഗ്ഗങ്ങൾ കൃഷി ചെയ്യുകയും ചെയ്യുക.",
            }[lang])
        elif nitrogen_kg_ha <= 560:
            guidance.append({
                "en": f"Available Nitrogen ({nitrogen_kg_ha} kg/ha) is in the Medium band.",
                "hi": f"उपलब्ध नाइट्रोजन ({nitrogen_kg_ha} kg/ha) मध्यम स्तर पर है।",
                "ml": f"ലഭ്യമായ നൈട്രജൻ ({nitrogen_kg_ha} kg/ha) മിതമായ അളവിലാണ്.",
            }[lang])
        else:
            guidance.append({
                "en": f"Available Nitrogen ({nitrogen_kg_ha} kg/ha) is High — avoid excess urea to prevent lodging and pest susceptibility.",
                "hi": f"नाइट्रोजन ({nitrogen_kg_ha} kg/ha) उच्च है — फसल गिरने और कीट जोखिम से बचने हेतु अतिरिक्त यूरिया न डालें।",
                "ml": f"നൈട്രജൻ ({nitrogen_kg_ha} kg/ha) ഉയർന്ന നിലയിലാണ് — അമിത യൂറിയ ഒഴിവാക്കുക.",
            }[lang])

    if phosphorus_kg_ha is not None:
        if phosphorus_kg_ha < 10:
            deficiencies.append({
                "en": f"Low Available Phosphorus ({phosphorus_kg_ha} kg/ha < 10 kg/ha)",
                "hi": f"फास्फोरस की कमी ({phosphorus_kg_ha} kg/ha < 10 kg/ha)",
                "ml": f"ഫോസ്ഫറസിന്റെ കുറവ് ({phosphorus_kg_ha} kg/ha < 10 kg/ha)",
            }[lang])
            guidance.append({
                "en": "Use Phosphate Solubilizing Bacteria (PSB) with organic compost and follow KVK crop-specific P guidance.",
                "hi": "जड़ विकास के लिए जैविक खाद के साथ पीएसबी (PSB) का प्रयोग करें और KVK अनुसार फास्फोरस दें।",
                "ml": "വേര് വളർച്ചയ്ക്കായി ജൈവവളത്തോടൊപ്പം PSB ഉപയോഗിക്കുകയും KVK നിർദ്ദേശം തേടുകയും ചെയ്യുക.",
            }[lang])
        elif phosphorus_kg_ha <= 25:
            guidance.append({
                "en": f"Available Phosphorus ({phosphorus_kg_ha} kg/ha) is Medium.",
                "hi": f"उपलब्ध फास्फोरस ({phosphorus_kg_ha} kg/ha) मध्यम है।",
                "ml": f"ലഭ്യമായ ഫോസ്ഫറസ് ({phosphorus_kg_ha} kg/ha) മിതമായ അളവിലാണ്.",
            }[lang])
        else:
            guidance.append({
                "en": f"Available Phosphorus ({phosphorus_kg_ha} kg/ha) is High — maintenance doses only.",
                "hi": f"फास्फोरस ({phosphorus_kg_ha} kg/ha) उच्च है — केवल रखरखाव मात्रा पर्याप्त है।",
                "ml": f"ഫോസ്ഫറസ് ({phosphorus_kg_ha} kg/ha) ഉയർന്നതാണ് — അധിക വളം ആവശ്യമില്ല.",
            }[lang])

    if potassium_kg_ha is not None:
        if potassium_kg_ha < 108:
            deficiencies.append({
                "en": f"Low Available Potassium ({potassium_kg_ha} kg/ha < 108 kg/ha)",
                "hi": f"पोटाश की कमी ({potassium_kg_ha} kg/ha < 108 kg/ha)",
                "ml": f"പൊട്ടാസ്യത്തിന്റെ കുറവ് ({potassium_kg_ha} kg/ha < 108 kg/ha)",
            }[lang])
            guidance.append({
                "en": "Incorporate crop residue compost and verify potassium requirement with KVK to support drought & disease resilience.",
                "hi": "सूखा व रोग सहनशीलता बढ़ाने हेतु फसल अवशेष कंपोस्ट मिलाएं और KVK से पोटाश सलाह लें।",
                "ml": "വരൾച്ചയെയും രോഗങ്ങളെയും പ്രതിരോധിക്കാൻ വിള അവശിഷ്ട കമ്പോസ്റ്റ് ചേർക്കുകയും KVK നിർദ്ദേശം തേടുകയും ചെയ്യുക.",
            }[lang])
        elif potassium_kg_ha <= 280:
            guidance.append({
                "en": f"Available Potassium ({potassium_kg_ha} kg/ha) is Medium.",
                "hi": f"उपलब्ध पोटाश ({potassium_kg_ha} kg/ha) मध्यम है।",
                "ml": f"ലഭ്യമായ പൊട്ടാസ്യം ({potassium_kg_ha} kg/ha) മിതമായ അളവിലാണ്.",
            }[lang])
        else:
            guidance.append({
                "en": f"Available Potassium ({potassium_kg_ha} kg/ha) is High.",
                "hi": f"उपलब्ध पोटाश ({potassium_kg_ha} kg/ha) उच्च है।",
                "ml": f"ലഭ്യമായ പൊട്ടാസ്യം ({potassium_kg_ha} kg/ha) ഉയർന്നതാണ്.",
            }[lang])

    if organic_carbon_pct is not None:
        if organic_carbon_pct < 0.5:
            deficiencies.append({
                "en": f"Low Organic Carbon ({organic_carbon_pct}% < 0.5%)",
                "hi": f"जैविक कार्बन की कमी ({organic_carbon_pct}% < 0.5%)",
                "ml": f"ജൈവ കാർബണിന്റെ കുറവ് ({organic_carbon_pct}% < 0.5%)",
            }[lang])
            guidance.append({
                "en": "Apply decomposed Farmyard Manure (FYM), vermicompost, or green manuring (dhaincha/sunhemp) to rebuild soil carbon.",
                "hi": "जैविक कार्बन बढ़ाने हेतु सड़ी गोबर खाद (FYM), वर्मीकंपोस्ट या हरी खाद (ढैंचा/सनई) अपनाएं।",
                "ml": "മണ്ണിലെ ജൈവ കാർബൺ വർദ്ധിപ്പിക്കാൻ ചാണകപ്പൊടി, മണ്ണിര കമ്പോസ്റ്റ് അല്ലെങ്കിൽ പച്ചിലവളം ചേർക്കുക.",
            }[lang])
        else:
            guidance.append({
                "en": f"Organic Carbon ({organic_carbon_pct}%) is adequate to good.",
                "hi": f"जैविक कार्बन ({organic_carbon_pct}%) संतोषजनक से अच्छा है।",
                "ml": f"ജൈവ കാർബൺ ({organic_carbon_pct}%) തൃപ്തികരമായ നിലയിലാണ്.",
            }[lang])

    if soil_test_required:
        guidance.append(SOIL_TEXT["general_organic"][lang])
    elif not deficiencies:
        guidance.append({
            "en": "Maintain integrated nutrient management using organic compost alongside verified Soil Health Card intervals.",
            "hi": "नियमित सॉइल हेल्थ कार्ड जांच अंतराल के साथ जैविक खाद द्वारा एकीकृत पोषक प्रबंधन बनाए रखें।",
            "ml": "കൃത്യമായ ഇടവേളകളിൽ മണ്ണ് പരിശോധിച്ച് ജൈവവളങ്ങൾ ഉൾപ്പെടുത്തിയുള്ള സംയോജിത വളപ്രയോഗം തുടരുക.",
        }[lang])

    condition_parts = [f"{soil_type}", ph_status]
    if crop_target:
        condition_parts.append(crop_target)
    condition_str = " · ".join(condition_parts)

    if req_lang not in ("en", "hi", "ml"):
        condition_str = translate_from_english(condition_str, req_lang)
        deficiencies = translate_list_from_english(deficiencies, req_lang)
        guidance = translate_list_from_english(guidance, req_lang)

    return {
        "soil_condition": condition_str,
        "deficiencies": deficiencies,
        "guidance": guidance,
        "soil_test_required": soil_test_required,
    }
